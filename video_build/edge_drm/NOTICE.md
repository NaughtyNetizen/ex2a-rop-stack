# 来源说明

`constants.py`、`exceptions.py`、`drm.py` 三个文件取自
[rany2/edge-tts](https://github.com/rany2/edge-tts) 7.4.2（PyPI: `edge-tts`），
只用于在本地计算 Edge「大声朗读」端点所需的 `Sec-MS-GEC` v2 令牌。

- 上游许可证：LGPL-3.0-only AND MIT（见分发信息 `License-Expression`）
- 本项目未修改算法，只把 `aiohttp` 依赖用空壳顶替（见 `video_build/edge_token.py`）

如需完整功能请直接安装上游包：`pip install edge-tts`
