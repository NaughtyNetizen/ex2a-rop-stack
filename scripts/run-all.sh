#!/usr/bin/env bash
# 批量复跑全部利用脚本，逐题打印输出与退出码。
# ret2csu64 依赖旧版 crt，需在 docker/ 的 gcc 9 + glibc 2.31 容器内执行；
# 在实机上该题会以非零退出码结束，属预期。
set -u
cd "$(dirname "$0")/.."
bash scripts/build-challenges.sh
export PYTHONPATH="$PWD/exploits"
for s in ret2text ret2libc1 ret2libc2 ret2libc3 ret2syscall ret2csu64 ret2shellcode; do
  echo "===== $s ====="
  timeout 180 python3 "exploits/exp_$s.py" 2>&1 || echo "[exit code $?]"
done
