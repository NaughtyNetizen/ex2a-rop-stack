#!/usr/bin/env python3
"""打印 ret2shellcode 靶机进程的 .bss 与 [stack] 映射。

靶机用 -z execstack 链接（PT_GNU_STACK=RWE），所以可执行的是"栈"，不是 .bss：
    .bss   -> rw-p   可写不可执行，跳过去必 SIGSEGV
    [stack]-> rwxp   可写可执行，把 shellcode 放栈上才有机会
"""
import subprocess, time

p = subprocess.Popen(["./challenges/ret2shellcode/ret2shellcode"],
                     stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                     stderr=subprocess.DEVNULL, text=True, bufsize=1)
time.sleep(0.3)
p.stdin.write("A\n")
p.stdin.flush()
time.sleep(0.3)
print(p.stdout.readline().rstrip())
print(p.stdout.readline().rstrip())
for line in open(f"/proc/{p.pid}/maps"):
    if "ret2shellcode" in line or "[stack]" in line:
        print(line.rstrip())
p.kill()
