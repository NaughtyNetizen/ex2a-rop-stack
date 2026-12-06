#!/usr/bin/env python3
"""计算 Edge「大声朗读」端点要的 Sec-MS-GEC v2 令牌。

算法来自 edge-tts 包（本项目只用到 drm.py 的纯 Python 部分，已放在 edge_drm/）；
它依赖 aiohttp 仅用于类型标注，这里用一个空壳顶替，省掉整个 aiohttp。
"""
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))

if "aiohttp" not in sys.modules:
    _stub = types.ModuleType("aiohttp")
    _stub.ClientResponseError = type("ClientResponseError", (Exception,), {})
    sys.modules["aiohttp"] = _stub

if HERE not in sys.path:
    sys.path.insert(0, HERE)

from edge_drm import constants, drm          # noqa: E402

SEC_MS_GEC_VERSION = constants.SEC_MS_GEC_VERSION
TRUSTED_CLIENT_TOKEN = constants.TRUSTED_CLIENT_TOKEN
WSS_URL = constants.WSS_URL


def token() -> str:
    return drm.DRM.generate_sec_ms_gec()


if __name__ == "__main__":
    print("version:", SEC_MS_GEC_VERSION)
    print("gec    :", token())
