#!/usr/bin/env python3
"""
多模态文档转换器 - 主程序
将 PDF/DOCX 等文档转换为 Markdown,保留多媒体内容
"""

import os
import sys
import json
from pathlib import Path
from typing import List, Dict

# 导入其他模块
from document_ir import DocumentIRBuilder, parse_pdf_to_ir
from image_recognizer import ImageContentRecognizer
from audio_transcriber import AudioTranscriber


class MultimodalDocConverter:
    """多模态文档转换器"""
    
    def __init__(self, output_dir: str = 'output'):
        self.output_dir = Path(output_dir)
        self.assets_dir = self.output_dir / 'assets'
        
        # 创建目录结构
        (self.assets_dir / 'images').mkdir(parents=True, exist_ok=True)
        (self.assets_dir / 'audio').mkdir(parents=True, exist_ok=True)
        (self.assets_dir / 'formulas').mkdir(parents=True, exist_ok=True)
        
        # 初始化识别器
        self.image_recognizer = ImageContentRecognizer()
        self.audio_transcriber = AudioTranscriber()
    
    def convert(self, input_path: str) -> str:
        """转换文档"""
        print(f"开始转换文档: {input_path}")
        
        # 1. 解析文档,构建 IR
        print("\n[1/5] 解析文档结构...")
        if input_path.endswith('.pdf'):
            builder = parse_pdf_to_ir(input_path)
        elif input_path.endswith('.docx'):
            builder = self._parse_docx(input_path)
        else:
            raise ValueError(f"不支持的文件格式: {input_path}")
        
        print(f"  提取了 {len(builder.blocks)} 个文档块")
        
        # 2. 提取多媒体文件
        print("\n[2/5] 提取多媒体文件...")
        self._extract_media(builder, input_path)
        
        # 3. OCR 图片识别
        print("\n[3/5] OCR 图片识别...")
        self._process_images(builder)
        
        # 4. 音频转录
        print("\n[4/5] 音频转录...")
        self._process_audios(builder)
        
        # 5. 生成 Markdown
        print("\n[5/5] 生成 Markdown...")
        markdown_path = self._generate_markdown(builder)
        
        print(f"\n✓ 转换完成: {markdown_path}")
        return str(markdown_path)
    
    def _parse_docx(self, docx_path: str) -> DocumentIRBuilder:
        """解析 DOCX 文档"""
        from docx import Document
        
        builder = DocumentIRBuilder()
        doc = Document(docx_path)
        
        for para_index, para in enumerate(doc.paragraphs):
            if not para.text.strip():
                continue
            
            # 判断是否为标题
            if para.style.name.startswith('Heading'):
                level = int(para.style.name.split()[-1])
                builder.add_block(
                    'heading',
                    text=para.text,
                    order_index=para_index,
                    style={'level': level}
                )
            else:
                builder.add_block(
                    'paragraph',
                    text=para.text,
                    order_index=para_index
                )
        
        # 提取图片
        for rel in doc.part.rels.values():
            if "image" in rel.target_ref:
                image_index = len([b for b in builder.blocks if b.block_type == 'image'])
                builder.add_block(
                    'image',
                    media_ref=f"assets/images/img_{image_index:03d}.png",
                    metadata={'rel_id': rel.rId}
                )
        
        return builder
    
    def _extract_media(self, builder: DocumentIRBuilder, input_path: str):
        """提取多媒体文件"""
        import fitz
        
        doc = fitz.open(input_path)
        
        for block in builder.blocks:
            if block.block_type == 'image' and block.metadata:
                # 提取图片
                xref = block.metadata.get('xref')
                if xref:
                    pix = fitz.Pixmap(doc, xref)
                    output_path = self.output_dir / block.media_ref
                    
                    if pix.n - pix.alpha < 4:  # RGB
                        pix.save(str(output_path))
                    else:  # CMYK
                        pix = fitz.Pixmap(fitz.csRGB, pix)
                        pix.save(str(output_path))
        
        doc.close()
    
    def _process_images(self, builder: DocumentIRBuilder):
        """处理图片:OCR + 公式识别"""
        image_blocks = [b for b in builder.blocks if b.block_type == 'image']
        
        for idx, block in enumerate(image_blocks):
            img_path = self.output_dir / block.media_ref
            
            if not img_path.exists():
                continue
            
            print(f"  [{idx+1}/{len(image_blocks)}] 识别: {img_path.name}")
            
            result = self.image_recognizer.recognize_image(str(img_path))
            
            if not block.metadata:
                block.metadata = {}
            
            if result['is_formula']:
                block.metadata['latex'] = result['latex']
                print(f"    → 数学公式: {result['latex']}")
            elif result['ocr_text']:
                block.metadata['ocr_text'] = result['ocr_text']
                block.metadata['ocr_confidence'] = result['confidence']
                print(f"    → OCR: {result['ocr_text'][:30]}...")
    
    def _process_audios(self, builder: DocumentIRBuilder):
        """处理音频:语音转录"""
        audio_blocks = [b for b in builder.blocks if b.block_type == 'audio']
        
        for idx, block in enumerate(audio_blocks):
            audio_path = self.output_dir / block.media_ref
            
            if not audio_path.exists():
                continue
            
            print(f"  [{idx+1}/{len(audio_blocks)}] 转录: {audio_path.name}")
            
            result = self.audio_transcriber.transcribe(str(audio_path))
            
            if not block.metadata:
                block.metadata = {}
            
            block.metadata['transcript'] = result['text']
            print(f"    → 转录: {result['text'][:30]}...")
    
    def _generate_markdown(self, builder: DocumentIRBuilder) -> Path:
        """生成 Markdown 文档"""
        markdown_lines = []
        
        for block in builder.blocks:
            md = self._block_to_markdown(block)
            if md:
                markdown_lines.append(md)
        
        # 写入文件
        output_path = self.output_dir / 'document.md'
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(''.join(markdown_lines))
        
        return output_path
    
    def _block_to_markdown(self, block) -> str:
        """将文档块转换为 Markdown"""
        if block.block_type == 'heading':
            level = block.style.get('level', 1) if block.style else 1
            return f"{'#' * level} {block.text}\n\n"
        
        elif block.block_type == 'paragraph':
            return f"{block.text}\n\n"
        
        elif block.block_type == 'image':
            md = f"![{block.block_id}]({block.media_ref})\n\n"
            
            # 添加 OCR 内容
            if block.metadata and 'ocr_text' in block.metadata:
                ocr_text = block.metadata['ocr_text']
                confidence = block.metadata.get('ocr_confidence', 0)
                
                if confidence < 0.8:
                    md += f"> **图片文字识别(需核验):**\n> {ocr_text}\n\n"
                else:
                    md += f"> **图片文字识别:**\n> {ocr_text}\n\n"
            
            # 添加 LaTeX 公式
            if block.metadata and 'latex' in block.metadata:
                latex = block.metadata['latex']
                md += f"$$\n{latex}\n$$\n\n"
            
            return md
        
        elif block.block_type == 'audio':
            md = f"[🔊 音频文件]({block.media_ref})\n\n"
            
            # 添加转录文本
            if block.metadata and 'transcript' in block.metadata:
                transcript = block.metadata['transcript']
                md += f"> **语音转文字:**\n> {transcript}\n\n"
            
            return md
        
        elif block.block_type == 'formula':
            return f"$$\n{block.text}\n$$\n\n"
        
        return ''


def main():
    """主函数"""
    if len(sys.argv) < 2:
        print("用法: python convert_document.py <input_file> [output_dir]")
        print("\n支持格式: PDF, DOCX")
        sys.exit(1)
    
    input_path = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else 'output'
    
    if not os.path.exists(input_path):
        print(f"错误: 文件不存在 - {input_path}")
        sys.exit(1)
    
    converter = MultimodalDocConverter(output_dir)
    markdown_path = converter.convert(input_path)
    
    print(f"\n转换完成! Markdown 文档: {markdown_path}")


if __name__ == '__main__':
    main()
