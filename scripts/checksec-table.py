#!/usr/bin/env python3
"""打印全部靶机的防护属性表（pwntools 的 ELF 属性，避免 checksec 的 terminfo 依赖）。"""
from pwn import ELF, context

context.log_level = "error"
BINS = ["ret2text", "ret2syscall", "ret2libc1", "ret2libc2",
        "ret2libc3", "ret2shellcode", "ret2csu64"]

print(f"{'binary':13s} {'bits':5s} {'NX':7s} {'PIE':6s} {'Canary':8s} RELRO")
print("-" * 58)
for b in BINS:
    e = ELF(f"./challenges/{b}/{b}", checksec=False)
    print(f"{b:13s} {e.bits:<5d} "
          f"{'on' if e.nx else 'off':7s} "
          f"{'on' if e.pie else 'off':6s} "
          f"{'yes' if e.canary else 'no':8s} {e.relro or 'none'}")
