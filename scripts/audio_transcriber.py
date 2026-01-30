#!/usr/bin/env python3
"""
音频转录器
支持多种音频格式的语音识别
"""

import os
import subprocess
from typing import List, Dict, Optional
from dataclasses import dataclass


@dataclass
class TranscriptSegment:
    """转录片段"""
    text: str
    start_time: float
    end_time: float
    confidence: float = 1.0


class AudioTranscriber:
    """音频转录"""
    
    def __init__(self, model: str = 'paddlespeech'):
        self.model = model
        self.asr = None
        self._init_model()
    
    def _init_model(self):
        """初始化 ASR 模型"""
        if self.model == 'paddlespeech':
            try:
                from paddlespeech.cli.asr import ASRExecutor
                self.asr = ASRExecutor()
                print("PaddleSpeech ASR 初始化成功")
            except ImportError:
                print("警告: PaddleSpeech 未安装,使用备用方案")
        else:
            print(f"不支持的模型: {self.model}")
    
    def transcribe(self, audio_path: str, 
                   language: str = 'zh',
                   with_timestamp: bool = False) -> Dict:
        """转录音频文件"""
        
        # 预处理:转换为 WAV 格式
        wav_path = self._convert_to_wav(audio_path)
        
        result = {
            'text': '',
            'segments': [],
            'language': language
        }
        
        if not self.asr:
            result['text'] = '[音频转录功能不可用]'
            return result
        
        try:
            # 执行转录
            if with_timestamp:
                # 带时间戳的转录(需要更高级的 API)
                result['segments'] = self._transcribe_with_timestamp(wav_path)
                result['text'] = ' '.join([seg.text for seg in result['segments']])
            else:
                # 简单转录
                text = self.asr(audio_file=wav_path, force_yes=True)
                result['text'] = text
        
        except Exception as e:
            print(f"转录失败: {e}")
            result['text'] = '[转录失败]'
        
        finally:
            # 清理临时文件
            if wav_path != audio_path and os.path.exists(wav_path):
                os.remove(wav_path)
        
        return result
    
    def _convert_to_wav(self, audio_path: str) -> str:
        """转换音频为 WAV 格式(16kHz, mono)"""
        if audio_path.endswith('.wav'):
            return audio_path
        
        output_path = audio_path.rsplit('.', 1)[0] + '_converted.wav'
        
        cmd = [
            'ffmpeg', '-i', audio_path,
            '-ar', '16000',  # 采样率 16kHz
            '-ac', '1',      # 单声道
            '-y',            # 覆盖已有文件
            output_path
        ]
        
        try:
            subprocess.run(cmd, check=True, 
                         stdout=subprocess.DEVNULL, 
                         stderr=subprocess.DEVNULL)
            return output_path
        except subprocess.CalledProcessError:
            print("警告: ffmpeg 转换失败,使用原始文件")
            return audio_path
        except FileNotFoundError:
            print("警告: ffmpeg 未安装,使用原始文件")
            return audio_path
    
    def _transcribe_with_timestamp(self, audio_path: str) -> List[TranscriptSegment]:
        """带时间戳的转录"""
        # 这需要更高级的 ASR API
        # 这里提供一个简化实现
        segments = []
        
        # 简化版:将音频切分为固定时长段
        # 实际应该使用 VAD(语音活动检测)
        text = self.asr(audio_file=audio_path, force_yes=True)
        
        # 假设平均每个字 0.3 秒
        words = list(text)
        time_per_char = 0.3
        
        current_time = 0.0
        for i, char in enumerate(words):
            segments.append(TranscriptSegment(
                text=char,
                start_time=current_time,
                end_time=current_time + time_per_char
            ))
            current_time += time_per_char
        
        return segments


def batch_transcribe_audios(audio_paths: List[str], output_json: str):
    """批量转录音频"""
    import json
    
    transcriber = AudioTranscriber()
    results = {}
    
    for audio_path in audio_paths:
        print(f"转录音频: {audio_path}")
        result = transcriber.transcribe(audio_path)
        results[audio_path] = result
        
        print(f"  → 转录文本: {result['text'][:50]}...")
    
    with open(output_json, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    print(f"\n结果已保存到: {output_json}")


if __name__ == '__main__':
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python audio_transcriber.py <audio1> [audio2 ...] [--output result.json]")
        sys.exit(1)
    
    # 解析参数
    audios = []
    output_json = 'transcript_results.json'
    
    i = 1
    while i < len(sys.argv):
        if sys.argv[i] == '--output' and i + 1 < len(sys.argv):
            output_json = sys.argv[i + 1]
            i += 2
        else:
            audios.append(sys.argv[i])
            i += 1
    
    batch_transcribe_audios(audios, output_json)
