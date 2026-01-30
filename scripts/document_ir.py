#!/usr/bin/env python3
"""
文档中间结构(IR)构建器
负责解析文档并生成统一的 DocumentBlock 序列
"""

from dataclasses import dataclass, asdict
from typing import Optional, List, Dict
import json


@dataclass
class DocumentBlock:
    """文档块的统一表示"""
    block_id: str
    block_type: str  # paragraph/heading/image/audio/formula/table
    text: Optional[str] = None
    media_ref: Optional[str] = None
    bbox: Optional[tuple] = None  # (x, y, width, height)
    page_index: int = 0
    order_index: int = 0
    style: Optional[Dict] = None
    metadata: Optional[Dict] = None
    
    def to_dict(self):
        return asdict(self)


class DocumentIRBuilder:
    """构建文档中间表示"""
    
    def __init__(self):
        self.blocks: List[DocumentBlock] = []
        self.block_counter = 0
    
    def add_block(self, block_type: str, **kwargs) -> DocumentBlock:
        """添加一个文档块"""
        self.block_counter += 1
        block = DocumentBlock(
            block_id=f"{block_type}_{self.block_counter:04d}",
            block_type=block_type,
            **kwargs
        )
        self.blocks.append(block)
        return block
    
    def sort_blocks(self):
        """按页码和位置排序"""
        self.blocks.sort(key=lambda b: (
            b.page_index,
            b.bbox[1] if b.bbox else b.order_index,  # y坐标
            b.bbox[0] if b.bbox else 0  # x坐标
        ))
        
        # 重新分配 order_index
        for idx, block in enumerate(self.blocks):
            block.order_index = idx
    
    def detect_heading_level(self, text: str, font_size: float, 
                            is_bold: bool = False) -> Optional[int]:
        """根据字号和样式推断标题级别"""
        if not text or len(text) > 100:
            return None
        
        # 检测编号模式
        if text.startswith(('# ', '## ', '### ')):
            return text.count('#')
        
        # 检测中文编号
        chinese_nums = ['一、', '二、', '三、', '四、', '五、']
        if any(text.startswith(num) for num in chinese_nums):
            return 1
        
        # 基于字号判断
        if font_size >= 20:
            return 1
        elif font_size >= 16:
            return 2
        elif font_size >= 14 and is_bold:
            return 3
        
        return None
    
    def export_json(self, path: str):
        """导出为 JSON 格式"""
        data = {
            'blocks': [b.to_dict() for b in self.blocks],
            'metadata': {
                'total_blocks': len(self.blocks),
                'block_types': self._count_types()
            }
        }
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def _count_types(self) -> Dict[str, int]:
        """统计各类型块的数量"""
        counts = {}
        for block in self.blocks:
            counts[block.block_type] = counts.get(block.block_type, 0) + 1
        return counts


def parse_pdf_to_ir(pdf_path: str) -> DocumentIRBuilder:
    """解析 PDF 并构建 IR"""
    import fitz
    import pdfplumber
    
    builder = DocumentIRBuilder()
    
    # 使用 pdfplumber 提取文本和布局
    with pdfplumber.open(pdf_path) as pdf:
        for page_num, page in enumerate(pdf.pages):
            # 提取文本块
            words = page.extract_words()
            
            for word in words:
                # 检测是否为标题
                level = builder.detect_heading_level(
                    word['text'],
                    word.get('height', 12),
                    word.get('bold', False)
                )
                
                if level:
                    builder.add_block(
                        'heading',
                        text=word['text'],
                        page_index=page_num,
                        bbox=(word['x0'], word['top'], 
                              word['x1'] - word['x0'], 
                              word['bottom'] - word['top']),
                        style={'level': level}
                    )
                else:
                    builder.add_block(
                        'paragraph',
                        text=word['text'],
                        page_index=page_num,
                        bbox=(word['x0'], word['top'], 
                              word['x1'] - word['x0'], 
                              word['bottom'] - word['top'])
                    )
    
    # 使用 PyMuPDF 提取图片
    doc = fitz.open(pdf_path)
    for page_num in range(len(doc)):
        page = doc[page_num]
        image_list = page.get_images()
        
        for img_index, img in enumerate(image_list):
            xref = img[0]
            bbox = page.get_image_bbox(img)
            
            builder.add_block(
                'image',
                media_ref=f"assets/images/page{page_num}_img{img_index}.png",
                page_index=page_num,
                bbox=(bbox.x0, bbox.y0, bbox.width, bbox.height),
                metadata={'xref': xref}
            )
    
    builder.sort_blocks()
    return builder


if __name__ == '__main__':
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python document_ir.py <pdf_path> [output_json]")
        sys.exit(1)
    
    pdf_path = sys.argv[1]
    output_json = sys.argv[2] if len(sys.argv) > 2 else 'document_ir.json'
    
    print(f"解析文档: {pdf_path}")
    builder = parse_pdf_to_ir(pdf_path)
    
    print(f"共提取 {len(builder.blocks)} 个文档块")
    print("类型统计:", builder._count_types())
    
    builder.export_json(output_json)
    print(f"已导出到: {output_json}")
