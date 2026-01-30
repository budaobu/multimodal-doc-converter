# 技术架构参考

本文档详细说明多模态文档转换的核心技术选型与架构决策。

## 架构设计原则

### 1. 中间表示(IR)优先

**为什么不直接转 Markdown?**

直接转换会导致:
- 结构信息丢失(标题层级、阅读顺序)
- 多媒体位置混乱
- 无法后续处理(OCR、转录插入位置)

**解决方案:**

构建统一的 `DocumentBlock` 数据结构,包含:
- 块类型(paragraph/heading/image/audio)
- 页码与位置信息(bbox)
- 原始内容与引用
- 元数据(样式、置信度)

这样可以:
- 精确排序重建阅读顺序
- 知道在哪里插入 OCR/转录内容
- 支持多次后处理而不破坏结构

### 2. 模块解耦

每个处理模块独立,通过 IR 交换数据:

```
文档解析 → IR 构建 → 多媒体提取 → 内容识别 → Markdown 生成
   ↓           ↓           ↓            ↓           ↓
  PDF       Block[]     图片/音频      OCR/ASR    .md文件
```

好处:
- 可以单独替换模型(如换用 Whisper ASR)
- 可以跳过某些步骤(如不需要音频转录)
- 便于测试和调试

### 3. 渐进式增强

基础转换 → OCR识别 → 数学公式 → 音频转录

每一层都是可选的增强,不影响核心流程。

## 技术选型对比

### PDF 解析库

| 库 | 优势 | 劣势 | 适用场景 |
|---|---|---|---|
| pdfplumber | 文本提取准确,保留布局 | 不支持嵌入对象 | 文本为主的文档 |
| PyMuPDF | 图片/音频提取,性能好 | 文本布局不如 pdfplumber | 多媒体文档 |
| pdfminer | 底层控制强 | API 复杂,学习成本高 | 特殊格式解析 |

**推荐组合:** pdfplumber(文本) + PyMuPDF(媒体)

### OCR 引擎

| 引擎 | 优势 | 劣势 | 选择理由 |
|---|---|---|---|
| PaddleOCR | 中文效果好,支持多语言 | 安装包大 | **推荐** |
| Tesseract | 开源经典,部署简单 | 中文识别较差 | 英文文档可用 |
| EasyOCR | 界面友好 | 速度慢 | 快速原型 |

### 数学公式识别

| 方案 | 效果 | 速度 | 说明 |
|---|---|---|---|
| pix2tex | LaTeX准确 | 中等 | **推荐**,专门训练 |
| PaddleOCR 数学模型 | 一般 | 快 | 集成方便 |
| Mathpix API | 最好 | 快 | 需要付费 |

### 语音识别

| 引擎 | 优势 | 劣势 | 选择 |
|---|---|---|---|
| PaddleSpeech | 中文好,免费 | 功能有限 | 基础转录 |
| Whisper | 多语言,效果好 | 需要 OpenAI | **推荐**高质量 |
| 科大讯飞 API | 商业级准确 | 付费 | 生产环境 |

## 核心算法详解

### 1. 文档块排序算法

```python
def sort_blocks(blocks):
    """
    排序规则:
    1. 先按页码(page_index)
    2. 同页内按 y 坐标(从上到下)
    3. 同行内按 x 坐标(从左到右)
    """
    return sorted(blocks, key=lambda b: (
        b.page_index,
        b.bbox[1] if b.bbox else 0,  # y
        b.bbox[0] if b.bbox else 0   # x
    ))
```

**复杂场景处理:**

双栏布局:需要先识别列分界,再分别排序
表格:识别单元格,按行列顺序
脚注:单独提取,放在页面末尾

### 2. 标题层级识别

基于多特征综合判断:

```python
def detect_heading(text, font_size, is_bold, is_numbered):
    """
    特征权重:
    - 编号模式(1./一、): 权重 0.8
    - 字号大于正文: 权重 0.6
    - 加粗: 权重 0.4
    - 文本长度短: 权重 0.3
    """
    score = 0
    
    if has_number_prefix(text):
        score += 0.8
        level = extract_level_from_number(text)
    
    if font_size > 14:
        score += 0.6
        level = font_size_to_level(font_size)
    
    if is_bold:
        score += 0.4
    
    if len(text) < 50:
        score += 0.3
    
    return level if score > 0.7 else None
```

### 3. OCR 置信度处理

```python
def should_include_ocr(confidence, text_length):
    """
    规则:
    - 置信度 > 0.9: 直接采用
    - 置信度 0.7-0.9: 标注"需核验"
    - 置信度 < 0.7: 仅在文本很短时采用
    """
    if confidence > 0.9:
        return True, "可信"
    elif confidence > 0.7:
        return True, "需核验"
    elif text_length < 10 and confidence > 0.5:
        return True, "低置信度"
    else:
        return False, "识别失败"
```

## 性能优化策略

### 1. 批量处理

```python
# 不好的做法
for image in images:
    ocr_result = ocr.ocr(image)

# 优化:批量处理
ocr_results = ocr.ocr(images, batch_size=8)
```

### 2. 并行处理

```python
from concurrent.futures import ProcessPoolExecutor

def process_page(page_data):
    # 独立处理每一页
    pass

with ProcessPoolExecutor(max_workers=4) as executor:
    results = list(executor.map(process_page, pages))
```

### 3. 增量缓存

```python
import hashlib
import pickle

def get_cache_key(file_path):
    with open(file_path, 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()

def cached_ocr(image_path):
    cache_key = get_cache_key(image_path)
    cache_file = f".cache/{cache_key}.pkl"
    
    if os.path.exists(cache_file):
        return pickle.load(open(cache_file, 'rb'))
    
    result = ocr.ocr(image_path)
    pickle.dump(result, open(cache_file, 'wb'))
    return result
```

## 质量控制检查点

转换完成后应检查:

1. **结构完整性**
   - 标题层级是否正确
   - 段落顺序是否符合阅读习惯

2. **媒体引用**
   - 所有图片路径是否有效
   - 音频文件是否存在

3. **识别质量**
   - OCR 置信度分布
   - 公式渲染是否正确
   - 音频转录语义通顺

4. **格式规范**
   - Markdown 语法正确
   - 相对路径可用
   - 特殊字符转义

## 常见问题排查

### PDF 解析失败

**症状:** 提取不到文本或图片
**原因:** 
- 扫描版 PDF(需要 OCR)
- 加密 PDF
- 特殊编码

**解决:**
```python
# 检测是否为扫描版
if len(page.extract_text()) < 50:
    # 对整页进行 OCR
    page_image = page.to_image()
    text = ocr.ocr(page_image)
```

### OCR 识别率低

**症状:** 大量乱码或遗漏
**原因:**
- 图片分辨率低
- 倾斜角度大
- 背景干扰

**解决:**
```python
# 预处理图片
from PIL import Image, ImageEnhance

img = Image.open(path)
# 提高对比度
enhancer = ImageEnhance.Contrast(img)
img = enhancer.enhance(2.0)
# 二值化
img = img.convert('L')
```

### 数学公式识别错误

**症状:** LaTeX 语法错误或渲染失败
**原因:**
- 公式图片质量差
- 复杂公式支持不足

**解决:**
```python
# 验证 LaTeX
from sympy.parsing.latex import parse_latex

try:
    parse_latex(latex_str)
except:
    # 降级:保留原图
    return None
```

## 扩展方向

未来可以增强的功能:

1. **表格识别** - 保留表格结构转为 Markdown 表格
2. **版面分析** - 识别双栏、文本框等复杂布局
3. **图表理解** - 识别图表类型,提取数据
4. **多语言** - 自动检测语言并选择合适模型
5. **增量更新** - 只处理变化的内容
6. **交互校对** - 提供界面让用户修正识别结果
