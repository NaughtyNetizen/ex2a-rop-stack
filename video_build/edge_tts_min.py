#!/usr/bin/env python3
"""极简 Edge TTS 客户端（websocket 直连 Edge「大声朗读」端点）。

声音用微软的神经网络语音（zh-CN-XiaoxiaoNeural），中英混读比 SAPI / 翻译朗读自然。
握手需要 Sec-MS-GEC v2 令牌（30 分钟一换）与 ConnectionId，令牌算法见 edge_token.py。

唯一外部依赖是 websockets（纯 Python）：`pip install websockets`，
或把安装目录放进环境变量 EDGE_TTS_PYLIB。没装也不影响 --no-voice 预览，
narration.py 会自动退到备用端点。
"""
import asyncio
import os
import sys
import time
import uuid

import edge_token as tk

VOICE = "zh-CN-XiaoxiaoNeural"
RATE = "+45%"
PITCH = "+0Hz"

_ws = None


def _websockets():
    """懒加载 websockets，缺依赖时只在真正要合成时才报错。"""
    global _ws
    if _ws is not None:
        return _ws
    try:
        import websockets
    except ImportError:
        lib = os.environ.get("EDGE_TTS_PYLIB")
        if not lib:
            raise RuntimeError(
                "缺少依赖 websockets：pip install websockets，"
                "或把安装目录写进环境变量 EDGE_TTS_PYLIB") from None
        sys.path.insert(0, lib)
        import websockets
    _ws = websockets
    return _ws


def ssml(text: str, voice: str = VOICE, rate: str = RATE, pitch: str = PITCH) -> str:
    safe = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return ("<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='zh-CN'>"
            f"<voice name='{voice}'><prosody pitch='{pitch}' rate='{rate}' volume='+0%'>"
            f"{safe}</prosody></voice></speak>")


def _date() -> str:
    return time.strftime("%a %b %d %Y %H:%M:%S GMT+0000 (Coordinated Universal Time)",
                         time.gmtime())


async def _synth(text: str, out_path: str, voice: str, rate: str) -> None:
    websockets = _websockets()
    url = (f"{tk.WSS_URL}&ConnectionId={uuid.uuid4().hex}"
           f"&Sec-MS-GEC={tk.token()}&Sec-MS-GEC-Version={tk.SEC_MS_GEC_VERSION}")
    headers = {
        "Pragma": "no-cache",
        "Cache-Control": "no-cache",
        "Origin": "chrome-extension://jdiccldimpdaibmpdkjnbmckianbfold",
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36 Edg/143.0.0.0"),
        "Accept-Encoding": "gzip, deflate, br",
        "Accept-Language": "en-US,en;q=0.9",
        "Cookie": f"muid={uuid.uuid4().hex.upper()};",
    }
    async with websockets.connect(url, additional_headers=headers, max_size=None) as ws:
        await ws.send(
            f"X-Timestamp:{_date()}\r\n"
            "Content-Type:application/json; charset=utf-8\r\n"
            "Path:speech.config\r\n\r\n"
            '{"context":{"synthesis":{"audio":{"metadataoptions":'
            '{"sentenceBoundaryEnabled":"false","wordBoundaryEnabled":"false"},'
            '"outputFormat":"audio-24khz-48kbitrate-mono-mp3"}}}}'
        )
        await ws.send(
            f"X-RequestId:{uuid.uuid4().hex}\r\n"
            "Content-Type:application/ssml+xml\r\n"
            f"X-Timestamp:{_date()}Z\r\n"
            "Path:ssml\r\n\r\n" + ssml(text, voice, rate)
        )
        audio = bytearray()
        while True:
            frame = await asyncio.wait_for(ws.recv(), timeout=30)
            if isinstance(frame, bytes):
                if len(frame) < 2:
                    continue
                hlen = int.from_bytes(frame[:2], "big")
                header, payload = frame[2:2 + hlen], frame[2 + hlen:]
                # 音频帧的头里是 Content-Type:audio/mpeg，最后一帧只有请求号、没有音频
                if b"audio" in header and payload:
                    audio += payload
            elif "Path:turn.end" in frame:
                break
    if len(audio) < 500:
        raise RuntimeError(f"Edge TTS 返回的音频过短：{len(audio)}B")
    with open(out_path, "wb") as f:
        f.write(bytes(audio))


def synth_mp3(text: str, out_path: str, voice: str = VOICE, rate: str = RATE) -> None:
    asyncio.run(_synth(text, out_path, voice, rate))


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "edge_test.mp3"
    txt = sys.argv[2] if len(sys.argv) > 2 else "实验2A，ret2csu 的 GOT 劫持，uid 等于 0。"
    t0 = time.time()
    synth_mp3(txt, out)
    print(f"ok {os.path.getsize(out)}B in {time.time()-t0:.1f}s -> {out}")
