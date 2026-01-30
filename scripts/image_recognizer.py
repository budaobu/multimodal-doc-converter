#!/usr/bin/env python3
"""
图像内容识别器
处理 OCR 文字识别和数学公式识别
"""

import os
from typing import Dict, List, Optional
from dataclasses import dataclass


@dataclass
class OCRResult:
    """OCR 识别结果"""
    text: str
    confidence: float
    bbox: tuple
    is_formula: bool = False
    latex: Optional[str] = None


class ImageContentRecognizer:
    """图像内容识别"""
    
    def __init__(self, use_gpu: bool = False):
        self.ocr = None
        self.latex_ocr = None
        self.use_gpu = use_gpu
        self._init_models()
    
    def _init_models(self):
        """初始化识别模型"""
        try:
            from paddleocr import PaddleOCR
            self.ocr = PaddleOCR(
                use_angle_cls=True,
                lang='ch',
                use_gpu=self.use_gpu
            )
            print("PaddleOCR 初始化成功")
        except ImportError:
            print("警告: PaddleOCR 未安装,OCR 功能不可用")
        
        try:
            from pix2tex.cli import LatexOCR
            self.latex_ocr = LatexOCR()
            print("LaTeX OCR 初始化成功")
        except ImportError:
            print("警告: pix2tex 未安装,数学公式识别功能不可用")
    
    def recognize_image(self, img_path: str) -> Dict:
        """识别图片内容"""
        result = {
            'ocr_text': '',
            'confidence': 0.0,
            'is_formula': False,
            'latex': None,
            'text_blocks': []
        }
        
        if not os.path.exists(img_path):
            return result
        
        # 先判断是否为数学公式图片
        if self._is_formula_image(img_path):
            result['is_formula'] = True
            result['latex'] = self._recognize_formula(img_path)
            return result
        
        # 否则进行常规 OCR
        if self.ocr:
            ocr_result = self.ocr.ocr(img_path, cls=True)
            result['text_blocks'] = self._parse_ocr_result(ocr_result)
            result['ocr_text'] = ' '.join([b['text'] for b in result['text_blocks']])
            
            if result['text_blocks']:
                avg_conf = sum(b['confidence'] for b in result['text_blocks']) / len(result['text_blocks'])
                result['confidence'] = avg_conf
        
        return result
    
    def _is_formula_image(self, img_path: str) -> bool:
        """判断图片是否为数学公式"""
        from PIL import Image
        import numpy as np
        
        img = Image.open(img_path).convert('L')  # 转灰度
        img_array = np.array(img)
        
        # 简单启发式规则:
        # 1. 图片较小(宽高都小于 300px)
        # 2. 黑白像素对比明显
        # 3. 包含数学符号特征
        
        h, w = img_array.shape
        if w > 300 or h > 300:
            return False
        
        # 检查黑白对比度
        black_pixels = np.sum(img_array < 128)
        white_pixels = np.sum(img_array >= 128)
        contrast = abs(black_pixels - white_pixels) / (h * w)
        
        # 对比度高可能是公式
        return contrast > 0.5
    
    def _recognize_formula(self, img_path: str) -> Optional[str]:
        """识别数学公式"""
        if not self.latex_ocr:
            return None
        
        try:
            latex_str = self.latex_ocr(img_path)
            
            # 验证 LaTeX 语法
            if self._validate_latex(latex_str):
                return latex_str
        except Exception as e:
            print(f"公式识别失败: {e}")
        
        return None
    
    def _validate_latex(self, latex_str: str) -> bool:
        """验证 LaTeX 语法是否正确"""
        try:
            from sympy.parsing.latex import parse_latex
            parse_latex(latex_str)
            return True
        except:
            # 如果 SymPy 解析失败,仍然接受,可能是 SymPy 不支持的语法
            return len(latex_str) > 0 and '\\' in latex_str
    
    def _parse_ocr_result(self, ocr_result) -> List[Dict]:
        """解析 PaddleOCR 返回结果"""
        text_blocks = []
        
        if not ocr_result or not ocr_result[0]:
            return text_blocks
        
        for line in ocr_result[0]:
            if not line:
                continue
            
            bbox = line[0]
            text, confidence = line[1]
            
            text_blocks.append({
                'text': text,
                'confidence': confidence,
                'bbox': bbox
            })
        
        return text_blocks
    
    def render_formula_image(self, latex_str: str, output_path: str):
        """将 LaTeX 公式渲染为图片"""
        import matplotlib.pyplot as plt
        
        fig, ax = plt.subplots(figsize=(6, 2))
        ax.text(0.5, 0.5, f'${latex_str}$',
                fontsize=20, ha='center', va='center')
        ax.axis('off')
        
        plt.tight_layout()
        plt.savefig(output_path, dpi=150, bbox_inches='tight')
        plt.close()


def batch_recognize_images(image_paths: List[str], output_json: str):
    """批量识别图片"""
    import json
    
    recognizer = ImageContentRecognizer()
    results = {}
    
    for img_path in image_paths:
        print(f"识别图片: {img_path}")
        result = recognizer.recognize_image(img_path)
        results[img_path] = result
        
        if result['is_formula']:
            print(f"  → 识别为数学公式: {result['latex']}")
        else:
            print(f"  → OCR 文本: {result['ocr_text'][:50]}...")
    
    with open(output_json, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    print(f"\n结果已保存到: {output_json}")


if __name__ == '__main__':
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python image_recognizer.py <image1> [image2 ...] [--output result.json]")
        sys.exit(1)
    
    # 解析参数
    images = []
    output_json = 'ocr_results.json'
    
    i = 1
    while i < len(sys.argv):
        if sys.argv[i] == '--output' and i + 1 < len(sys.argv):
            output_json = sys.argv[i + 1]
            i += 2
        else:
            images.append(sys.argv[i])
            i += 1
    
    batch_recognize_images(images, output_json)
