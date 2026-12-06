#!/usr/bin/env python3
"""中文配音合成（离线缓存）。

优先用 Edge 的神经网络语音（zh-CN-XiaoxiaoNeural，语速 +90%，中英混读自然），
失败再退回 Google 翻译 TTS / 百度 TTS。每条字幕一个 wav，按（文本+音色+语速）
的 md5 缓存到 voice/。

朗读前会把字幕里的下划线、@、斜杠、等号这些"看着正常、读出来很怪"的符号换成
可读形式；字幕本身不改，仍然带下划线。
"""
import hashlib
import os
import re
import subprocess
import urllib.parse
import urllib.request
import wave

import edge_tts_min

HERE = os.path.dirname(os.path.abspath(__file__))
VOICE_DIR = os.path.join(HERE, "voice")
SR = 24000

VOICE = "zh-CN-XiaoxiaoNeural"
RATE = "+45%"


def speak_text(text: str) -> str:
    """把字幕文本改写成适合朗读的版本（只影响配音，不影响字幕）。"""
    t = text
    t = t.replace("uid=", "uid 等于").replace("libc_base", "libc base")
    t = t.replace("GOT", "GOT").replace("_", " ")
    t = t.replace("@", " ").replace("/", " ")
    t = t.replace("×3", "三题").replace("×", "乘")
    t = t.replace("→", "到").replace("->", "到")
    t = t.replace("=", " 等于 ")
    t = re.sub(r"[()\[\]{}<>\"'`|]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\s+([，。、；：])", r"\1", t)
    return t


def _mp3_url(text: str) -> str:
    q = urllib.parse.quote(text)
    return ("https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob"
            f"&tl=zh-CN&ttsspeed=1&q={q}")


def _baidu_url(text: str) -> str:
    q = urllib.parse.quote(text)
    return f"https://fanyi.baidu.com/gettts?lan=zh&text={q}&spd=5&source=web"


def _fetch(text: str, out_mp3: str) -> None:
    last = None
    for url in (_mp3_url(text), _baidu_url(text)):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            data = urllib.request.urlopen(req, timeout=25).read()
            if len(data) < 1500:
                raise RuntimeError(f"返回过短 {len(data)}B")
            with open(out_mp3, "wb") as f:
                f.write(data)
            return
        except Exception as e:
            last = e
    raise RuntimeError(f"TTS 全部端点失败：{last}")


def _key(text: str) -> str:
    return hashlib.md5(f"{VOICE}|{RATE}|{text}".encode("utf-8")).hexdigest()[:16]


def synth(text: str, force: bool = False) -> str:
    """返回 wav 路径（24000Hz 单声道）。"""
    spoken = speak_text(text)
    os.makedirs(VOICE_DIR, exist_ok=True)
    base = _key(spoken)
    wav = os.path.join(VOICE_DIR, base + ".wav")
    if os.path.exists(wav) and not force:
        return wav
    mp3 = os.path.join(VOICE_DIR, base + ".mp3")
    tag = ""
    if force or not os.path.exists(mp3):
        try:
            edge_tts_min.synth_mp3(spoken, mp3, VOICE, RATE)
        except Exception as e:                      # 缺 websockets / 断网时兜底
            print(f"[!] Edge TTS 不可用（{type(e).__name__}），改用备用端点：{spoken[:16]}")
            tag = "-alt"
            mp3 = os.path.join(VOICE_DIR, base + tag + ".mp3")
            _fetch(spoken, mp3)
    wav = os.path.join(VOICE_DIR, base + tag + ".wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", mp3,
                    "-ar", str(SR), "-ac", "1", "-sample_fmt", "s16", wav], check=True)
    return wav


def duration(wav_path: str) -> float:
    with wave.open(wav_path) as w:
        return w.getnframes() / float(w.getframerate())


def read_wav(wav_path: str):
    with wave.open(wav_path) as w:
        return w.readframes(w.getnframes()), w.getframerate()


if __name__ == "__main__":
    import sys
    for t in sys.argv[1:] or ["这是实验2A的演示视频"]:
        p = synth(t, force=True)
        print(f"{duration(p):.2f}s  {p}\n    speak: {speak_text(t)}")
