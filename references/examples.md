# 使用示例

本文档提供实际使用场景的完整示例。

## 基础用法

### 示例 1: 转换学术论文 PDF

**场景:** 将包含文字、图表、公式的学术论文转为 Markdown

```bash
# 运行转换
python scripts/convert_document.py paper.pdf output/paper

# 输出结构
output/paper/
├── document.md
└── assets/
    ├── images/
    │   ├── page0_img0.png  # 论文插图
    │   └── page3_img2.png  # 公式图片
    └── formulas/
        └── rendered_001.png
```

**生成的 Markdown 片段:**

```markdown
## 研究方法

本研究采用深度学习方法进行文本分类...

![page0_img0](assets/images/page0_img0.png)

> **图片文字识别:**
> 图1: 模型架构示意图,包含嵌入层、注意力机制和输出层

### 数学模型

我们定义损失函数为:

$$
\mathcal{L} = -\sum_{i=1}^{N} y_i \log(\hat{y}_i)
$$

其中 $N$ 表示样本数量...
```

### 示例 2: 转换演示文稿

**场景:** 将带有语音注释的演示 PDF 转为 Markdown

```bash
python scripts/convert_document.py presentation.pdf output/slides
```

**生成效果:**

```markdown
# 产品发布会

## 第一季度业绩

[🔊 音频文件](assets/audio/audio_001.wav)

> **语音转文字:**
> 各位下午好,今天我们要分享第一季度的业绩情况。
> 如图所示,我们的营收同比增长了 45%...

![chart](assets/images/chart.png)

> **图片文字识别:**
> 营收增长趋势图
> 2023 Q1: 1200万
> 2024 Q1: 1740万
```

## 高级用法

### 示例 3: 仅提取特定内容

只需要 OCR,不需要音频转录:

```python
from scripts.convert_document import MultimodalDocConverter

converter = MultimodalDocConverter('output')

# 覆盖音频处理方法
converter._process_audios = lambda builder: None

# 执行转换
converter.convert('document.pdf')
```

### 示例 4: 自定义 OCR 置信度阈值

```python
from scripts.image_recognizer import ImageContentRecognizer

class CustomRecognizer(ImageContentRecognizer):
    def recognize_image(self, img_path):
        result = super().recognize_image(img_path)
        
        # 只保留高置信度结果
        if result['confidence'] < 0.85:
            result['ocr_text'] = '[识别置信度过低,已忽略]'
        
        return result

# 使用自定义识别器
converter.image_recognizer = CustomRecognizer()
```

### 示例 5: 处理扫描版 PDF

扫描版 PDF 需要对整页进行 OCR:

```python
import fitz
from PIL import Image
import io

def convert_scanned_pdf(pdf_path, output_dir):
    doc = fitz.open(pdf_path)
    recognizer = ImageContentRecognizer()
    
    markdown_lines = []
    
    for page_num in range(len(doc)):
        page = doc[page_num]
        
        # 渲染整页为图片
        pix = page.get_pixmap(dpi=300)
        img_bytes = pix.tobytes("png")
        
        # 保存页面图片
        img_path = f"{output_dir}/page_{page_num}.png"
        with open(img_path, 'wb') as f:
            f.write(img_bytes)
        
        # OCR 识别
        result = recognizer.recognize_image(img_path)
        
        markdown_lines.append(f"## 第 {page_num + 1} 页\n\n")
        markdown_lines.append(f"![page](page_{page_num}.png)\n\n")
        markdown_lines.append(f"> {result['ocr_text']}\n\n")
    
    # 写入 Markdown
    with open(f"{output_dir}/document.md", 'w') as f:
        f.write(''.join(markdown_lines))

# 使用
convert_scanned_pdf('scanned.pdf', 'output')
```

## 批量处理

### 示例 6: 批量转换目录下所有 PDF

```python
import os
from pathlib import Path
from scripts.convert_document import MultimodalDocConverter

def batch_convert(input_dir, output_base_dir):
    converter = MultimodalDocConverter()
    
    pdf_files = Path(input_dir).glob('*.pdf')
    
    for pdf_path in pdf_files:
        print(f"处理: {pdf_path.name}")
        
        # 为每个文件创建独立输出目录
        output_dir = Path(output_base_dir) / pdf_path.stem
        converter.output_dir = output_dir
        
        try:
            converter.convert(str(pdf_path))
            print(f"✓ 完成: {output_dir}/document.md")
        except Exception as e:
            print(f"✗ 失败: {e}")

# 运行批量转换
batch_convert('input_pdfs/', 'output_batch/')
```

## 工作流集成

### 示例 7: 集成到自动化流程

```python
import os
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

class DocumentWatcher(FileSystemEventHandler):
    """监控目录,自动转换新文档"""
    
    def __init__(self, output_dir):
        self.converter = MultimodalDocConverter(output_dir)
    
    def on_created(self, event):
        if event.is_directory:
            return
        
        file_path = event.src_path
        
        if file_path.endswith(('.pdf', '.docx')):
            print(f"检测到新文档: {file_path}")
            
            try:
                result = self.converter.convert(file_path)
                print(f"转换完成: {result}")
                
                # 发送通知(可选)
                self.send_notification(result)
            except Exception as e:
                print(f"转换失败: {e}")
    
    def send_notification(self, result_path):
        # 发送邮件/消息通知
        pass

# 启动监控
observer = Observer()
observer.schedule(DocumentWatcher('output'), 'watch_dir', recursive=False)
observer.start()

print("开始监控目录...")
observer.join()
```

### 示例 8: 生成文档摘要

转换后自动生成摘要:

```python
def generate_summary(markdown_path):
    """从 Markdown 提取摘要"""
    with open(markdown_path, 'r') as f:
        content = f.read()
    
    # 提取标题
    import re
    headings = re.findall(r'^#+\s+(.+)$', content, re.MULTILINE)
    
    # 提取前几段
    paragraphs = content.split('\n\n')
    text_paragraphs = [p for p in paragraphs if not p.startswith(('#', '!', '>', '$', '['))]
    
    summary = {
        'title': headings[0] if headings else '未命名文档',
        'sections': headings[1:6],
        'preview': ' '.join(text_paragraphs[:3])[:300] + '...'
    }
    
    return summary

# 使用
markdown_path = 'output/document.md'
summary = generate_summary(markdown_path)

print(f"文档标题: {summary['title']}")
print(f"主要章节: {', '.join(summary['sections'])}")
print(f"内容预览: {summary['preview']}")
```

## 质量检查

### 示例 9: 验证转换质量

```python
def validate_conversion(markdown_path, assets_dir):
    """检查转换质量"""
    issues = []
    
    with open(markdown_path, 'r') as f:
        content = f.read()
    
    # 检查媒体引用
    import re
    image_refs = re.findall(r'!\[.*?\]\((.*?)\)', content)
    audio_refs = re.findall(r'\[.*?\]\((.*?\.wav)\)', content)
    
    for img_ref in image_refs:
        img_path = Path(assets_dir).parent / img_ref
        if not img_path.exists():
            issues.append(f"图片缺失: {img_ref}")
    
    for audio_ref in audio_refs:
        audio_path = Path(assets_dir).parent / audio_ref
        if not audio_path.exists():
            issues.append(f"音频缺失: {audio_ref}")
    
    # 检查 OCR 置信度警告
    low_confidence = content.count('需核验')
    if low_confidence > 0:
        issues.append(f"有 {low_confidence} 处 OCR 需要人工核验")
    
    # 检查公式渲染
    formulas = re.findall(r'\$\$(.+?)\$\$', content, re.DOTALL)
    for formula in formulas:
        if len(formula) < 3:
            issues.append(f"可疑公式: {formula}")
    
    return issues

# 使用
issues = validate_conversion('output/document.md', 'output/assets')

if issues:
    print("发现问题:")
    for issue in issues:
        print(f"  - {issue}")
else:
    print("✓ 转换质量检查通过")
```

## 性能优化

### 示例 10: 大文档分页处理

```python
def convert_large_pdf(pdf_path, output_dir, pages_per_batch=10):
    """分批处理大型 PDF"""
    import fitz
    
    doc = fitz.open(pdf_path)
    total_pages = len(doc)
    
    all_blocks = []
    
    for start in range(0, total_pages, pages_per_batch):
        end = min(start + pages_per_batch, total_pages)
        print(f"处理页面 {start}-{end}...")
        
        # 创建临时 PDF
        temp_doc = fitz.open()
        temp_doc.insert_pdf(doc, from_page=start, to_page=end-1)
        temp_path = f"temp_{start}_{end}.pdf"
        temp_doc.save(temp_path)
        temp_doc.close()
        
        # 转换这批页面
        batch_blocks = parse_pdf_to_ir(temp_path)
        all_blocks.extend(batch_blocks.blocks)
        
        # 清理
        os.remove(temp_path)
    
    doc.close()
    
    # 合并所有块
    builder = DocumentIRBuilder()
    builder.blocks = all_blocks
    builder.sort_blocks()
    
    return builder

# 使用
builder = convert_large_pdf('large_book.pdf', 'output')
# 继续后续处理...
```

这些示例覆盖了从基础用法到高级定制的各种场景,帮助你快速上手并根据需求调整。
