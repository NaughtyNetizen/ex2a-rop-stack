#!/usr/bin/env python3
"""统一测偏移：对每个靶机喂 cyclic，gdb 里读崩溃 PC，反推 buf->返回地址 的距离。
   ret2syscall / ret2csu* 的输入走 read，长度够；ret2shellcode 需要两轮，第一轮只拿地址。"""
from pwn import *
import subprocess, pathlib, re

context.log_level = "error"
CH = "/work/challenges"
# (name, 输入到达漏洞的方式, arch)
T = [
    ("ret2text", "stdin", "i386"),
    ("ret2syscall", "stdin", "i386"),
    ("ret2libc1", "stdin", "i386"),
    ("ret2libc2", "stdin", "i386"),
    ("ret2libc3", "stdin", "i386"),
    ("ret2csu32", "stdin", "i386"),
    ("ret2csu64", "stdin", "amd64"),
]
for name, _, arch in T:
    p = f"{CH}/{name}/{name}"
    context.arch = arch
    pat = cyclic(80, n=4)
    pathlib.Path("/tmp/c.bin").write_bytes(pat + b"\n" + pat + b"\n")
    pathlib.Path("/tmp/oc.gdb").write_text(
        "set pagination off\nhandle SIGSEGV stop nopass\nrun < /tmp/c.bin\n"
        "printf \"CR\\n\"\ninfo registers %s\nquit\n" % ("eip" if arch == "i386" else "rip"))
    r = subprocess.run(["gdb", "-q", "-batch", "-x", "/tmp/oc.gdb", p],
                       capture_output=True, text=True, errors="replace", timeout=90)
    m = re.search(r"(eip|rip)\s+(0x[0-9a-f]+)", r.stdout)
    if not m:
        print(f"{name:12s} no-crash"); continue
    pc = int(m.group(2), 16)
    key = p32(pc) if arch == "i386" else p64(pc)[:4]
    off = cyclic_find(key, n=4)
    print(f"{name:12s} pc={hex(pc)} offset={off}")
