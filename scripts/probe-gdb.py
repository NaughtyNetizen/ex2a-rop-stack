#!/usr/bin/env python3
"""容器内用 gdb 批量测溢出偏移：让程序自然跑到崩，读崩溃时的 PC，再用 cyclic_find 反推偏移。"""
import subprocess, pathlib, re
from pwn import cyclic, p32, p64, cyclic_find

ROOT = pathlib.Path("/work")
TARGETS = [
    ("ret2text", "i386", "vulnerable"),
    ("ret2shellcode", "i386", "vulnerable"),
    ("ret2syscall", "i386", "vulnerable"),
    ("ret2libc1", "i386", "vulnerable"),
    ("ret2libc2", "i386", "vulnerable"),
    ("ret2libc3", "i386", "vuln"),
    ("ret2csu32", "i386", "vulnerable"),
    ("ret2csu64", "amd64", "vulnerable"),
]

pat = cyclic(80, n=4)

for name, arch, fn in TARGETS:
    b = ROOT / "challenges" / name / name
    pathlib.Path("/tmp/payload.bin").write_bytes(pat)
    pc_reg = "pc" if arch == "i386" else "pc"
    script = f"""set pagination off
run < /tmp/payload.bin
printf "\\n>>>PC "
info registers {pc_reg} sp bp
quit
"""
    pathlib.Path("/tmp/probe.gdb").write_text(script)
    r = subprocess.run(f"gdb -q -batch -x /tmp/probe.gdb {b} 2>&1 | tr -d '\\0'",
                       shell=True, capture_output=True, text=True, errors="replace")
    out = r.stdout
    sig = re.search(r"Program received signal (\w+)", out)
    m = re.search(r">>>PC\s+" + pc_reg + "\s+(0x[0-9a-f]+)\s+sp\s+(0x[0-9a-f]+)\s+bp\s+(0x[0-9a-f]+)", out)
    if not m:
        print(f"{name:14s} FAILED  sig={sig.group(1) if sig else '-'}")
        print(out[-400:])
        continue
    pc = int(m.group(1), 16)
    n = 4 if arch == "i386" else 8
    off = cyclic_find((p32(pc) if arch == "i386" else p64(pc))[:n], n=n)
    print(f"{name:14s} sig={sig.group(1) if sig else '-':8s} PC={hex(pc)} SP={m.group(2)} BP={m.group(3)} offset={off}")
