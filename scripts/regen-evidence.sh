#!/usr/bin/env bash
set -u
cd ~/ex2a || exit 1
export PYTHONPATH=$PWD/exploits PWNLIB_NOTERM=1
mkdir -p output

run_local() {
  local name=$1
  echo "== $name"
  timeout 120 ./.venv/bin/python3 "exploits/exp_$name.py" > "output/evidence-$name.log" 2>&1
  echo "[exit=$?] -> output/evidence-$name.log ($(wc -l < "output/evidence-$name.log") 行)"
}

for n in ret2text ret2syscall ret2libc1 ret2libc2 ret2libc3 ret2shellcode; do
  run_local "$n"
done

echo "== ret2csu64 (docker, gcc9/glibc2.31)"
docker run --rm -v "$HOME/ex2a:/work" -w /work -e PWNLIB_NOTERM=1 -e PYTHONPATH=/work/exploits \
  ex2a-pwn python3 exploits/exp_ret2csu64.py > output/evidence-ret2csu64.log 2>&1
echo "[exit=$?] -> output/evidence-ret2csu64.log ($(wc -l < output/evidence-ret2csu64.log) 行)"

echo "--- 汇总关键行 ---"
for f in output/evidence-*.log; do
  printf '%-34s %s\n' "$f" "$(grep -E 'uid=|_GOT_SHELL|SIGSEGV|失败' "$f" | tail -1)"
done
