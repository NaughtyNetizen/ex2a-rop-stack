#!/usr/bin/env python3
"""在靶机上按视频分镜执行命令，逐行记录输出与时间戳，产出 /tmp/capture.json。

每个 segment = 视频里"敲一条命令 + 看它输出"的一幕。命令就是真正跑的命令，
输出就是真正的输出（不做任何修饰），时间戳用于让渲染器还原节奏。
"""
import json, os, subprocess, time

HOME = os.path.expanduser("~")
CWD = os.path.join(HOME, "ex2a")
ENV = dict(os.environ)
ENV.update({
    "PYTHONPATH": os.path.join(CWD, "exploits"),
    "PWNLIB_NOTERM": "1",
    "TERM": "dumb",
    "LANG": "C.UTF-8",
    "LC_ALL": "C.UTF-8",
})

SEGMENTS = [
    ("cd", "cd ~/ex2a && pwd",
     "cd ~/ex2a && pwd"),
    ("ls", "ls",
     "ls"),
    ("build", "sed -n '1,18p' scripts/build-challenges.sh",
     "sed -n '1,18p' scripts/build-challenges.sh"),
    ("aslr", "uname -sr; cat /proc/sys/kernel/randomize_va_space",
     "uname -sr; echo -n 'randomize_va_space = '; cat /proc/sys/kernel/randomize_va_space"),
    ("checksec", "./.venv/bin/python3 scripts/checksec-table.py",
     "./.venv/bin/python3 scripts/checksec-table.py"),
    ("maps", "./.venv/bin/python3 scripts/show-maps.py",
     "./.venv/bin/python3 scripts/show-maps.py"),
    ("src", "sed -n '7,17p' challenges/ret2text/challenge.c",
     "sed -n '7,17p' challenges/ret2text/challenge.c"),
    ("ret2text", "./.venv/bin/python3 exploits/exp_ret2text.py",
     "./.venv/bin/python3 exploits/exp_ret2text.py"),
    ("ret2libc1", "./.venv/bin/python3 exploits/exp_ret2libc1.py",
     "./.venv/bin/python3 exploits/exp_ret2libc1.py"),
    ("ret2libc2", "./.venv/bin/python3 exploits/exp_ret2libc2.py",
     "./.venv/bin/python3 exploits/exp_ret2libc2.py"),
    ("ret2libc3", "./.venv/bin/python3 exploits/exp_ret2libc3.py",
     "./.venv/bin/python3 exploits/exp_ret2libc3.py"),
    ("ret2syscall", "./.venv/bin/python3 exploits/exp_ret2syscall.py",
     "./.venv/bin/python3 exploits/exp_ret2syscall.py"),
    ("ret2csu64",
     'docker run --rm -v "$PWD":/work -w /work -e PWNLIB_NOTERM=1 \\\n'
     '     -e PYTHONPATH=/work/exploits ex2a-pwn \\\n'
     '     python3 exploits/exp_ret2csu64.py',
     'docker run --rm -v "$PWD":/work -w /work -e PWNLIB_NOTERM=1 '
     '-e PYTHONPATH=/work/exploits ex2a-pwn python3 exploits/exp_ret2csu64.py'),
    ("ret2shellcode", "./.venv/bin/python3 exploits/exp_ret2shellcode.py",
     "./.venv/bin/python3 exploits/exp_ret2shellcode.py"),
]

result = {"host": "192.168.10.1", "cwd": "~/ex2a", "segments": []}

for sid, shown, real in SEGMENTS:
    t0 = time.time()
    p = subprocess.Popen(["bash", "-lc", real], cwd=CWD, env=ENV,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         bufsize=1, errors="replace")
    lines = []
    for line in p.stdout:
        lines.append({"t": round(time.time() - t0, 3), "s": line.rstrip("\n")})
    p.wait()
    seg = {"id": sid, "cmd": shown, "elapsed": round(time.time() - t0, 3),
           "exit": p.returncode, "lines": lines}
    result["segments"].append(seg)
    print(f"[{sid}] {len(lines)} lines, {seg['elapsed']}s, exit={p.returncode}")

with open("/tmp/capture.json", "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=1)
print("written /tmp/capture.json", os.path.getsize("/tmp/capture.json"))
