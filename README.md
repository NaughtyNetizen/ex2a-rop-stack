# 实验 2A · 基于栈溢出的 ROP 利用

《软件与系统安全》实验作业，复现 ret2text / ret2shellcode / ret2syscall / ret2libc1-3，
并完成中级选做 ret2csu。

- 逐题代码与栈布局说明：[NOTES.md](NOTES.md)
- 结果记录与防护观察（写正式报告的参考）：[RESULT-2A.md](RESULT-2A.md)
- 正式报告 LaTeX 源与 PDF：`report_latex/main.tex`、`report_latex/main.pdf`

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
