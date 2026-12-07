# 实验 2A · 基于栈溢出的 ROP 利用

《软件与系统安全》实验作业，复现 ret2text / ret2shellcode / ret2syscall / ret2libc1-3，
并完成中级选做 ret2csu。

- 逐题代码与栈布局说明：[NOTES.md](NOTES.md)
- 结果记录与防护观察（写正式报告的参考）：[RESULT-2A.md](RESULT-2A.md)
- 正式报告 LaTeX 源与 PDF：`report_latex/main.tex`、`report_latex/main.pdf`
- 演示视频：`王文浩_202649210129088_ex2A_play.mp4`（3 分 27 秒，Windows Terminal 中的 cmd.exe 窗口 + Edge 神经网络语音配音）

## 演示视频是怎么来的

不是录屏，而是"真实输出重放"：先在靶机上按分镜跑一遍命令，逐行记下输出与时间戳
（`video_build/capture_remote.py` → `capture.json`），再用 PIL 逐帧画成 Windows Terminal
中 cmd.exe 窗口的样子，配音用 Edge 的神经网络语音（`zh-CN-XiaoxiaoNeural`，语速 +45%）。

`video_build/` 里只留了最终版的生成脚本与素材：

| 文件 | 作用 |
|---|---|
| `capture.json` | 13 段分镜的真实输出 + 每行时间戳（素材） |
| `capture_remote.py` | 在靶机上重跑一遍，重新产出 `capture.json` |
| `render.py` | 画帧、排时间轴、混音，产出 `ex2a_play.mp4` |
| `narration.py` | 旁白文本清洗 + 合成 + 缓存（`voice/`，不入库） |
| `edge_tts_min.py` / `edge_token.py` / `edge_drm/` | 直连 Edge「大声朗读」端点与 Sec-MS-GEC 令牌 |
| `run_remote.py` | 把本地脚本经 ssh stdin 送到靶机执行的小工具 |

```bash
cd video_build
python capture_remote.py            # 可选：重跑一遍靶机，刷新 capture.json
python render.py                    # 渲染 + 配音，产出 ex2a_play.mp4
python render.py --preview 12,52    # 只出静帧检查排版
python render.py --no-voice         # 不合成配音（离线、无依赖，用来检查画面）
```

配音依赖 `websockets`（纯 Python）：`pip install websockets`，或把安装目录写进
`EDGE_TTS_PYLIB`；缺依赖时会自动退回 Google/百度翻译 TTS 并在终端提示。

视频里的每一行输出都能在 `output/evidence-*.log` 里找到同样的内容；
`scripts/regen-evidence.sh` 可以在靶机上重跑七道题、整体刷新这些日志。

## 提交物命名

课程要求提交目录与文件名使用「姓名_学号_EX2A」形式，因此最终提交包内保留中文文件名；这是课程格式要求，属于 ASCII 路径约定的例外。仓库内不含中文路径，报告 PDF 同时保留在 `report_latex/main.pdf` 供日常编辑与查看。

## 复现

```bash
# Ubuntu 实机（需要 32 位工具链）
sudo apt-get install -y build-essential gcc-multilib libc6-dev-i386 gdb
bash scripts/build-challenges.sh
python3 -m venv .venv && ./.venv/bin/pip install "pwntools>=4.14" ropgadget
./.venv/bin/python3 exploits/exp_ret2text.py      # 其余 exp_*.py 同理
bash scripts/run-all.sh                           # 或一次复跑全部题目
```

靶机二进制不入库，由 `scripts/build-challenges.sh` 现场生成。
需要老 glibc / 老 crt 的题目（ret2csu）可用 `docker/Dockerfile.pwn` 起 gcc-9 + glibc 2.31 环境。

## 环境说明

| 用途 | 环境 | 说明 |
|---|---|---|
| 主要运行 | Ubuntu 22.04 / kernel 6.8 / gcc 11.4 / glibc 2.35 | 5 种课堂技术在此通过 |
| ret2csu | gcc 9.4 / glibc 2.31 | gcc-11 已不生成 `__libc_csu_init` |
| 未采用 | Windows + WSL2 | 该内核即使 `PT_GNU_STACK=RWE` 也拒绝执行栈上代码 |

## 结果速览

| 题目 | 结果 |
|---|---|
| ret2text / ret2syscall / ret2libc1 / ret2libc2 / ret2libc3 | 成功起 shell |
| ret2csu（选做） | 成功起 shell |
| ret2shellcode | 未完成，原因与后续方案见 RESULT-2A.md §6 |
