# 实验 2A 逐题代码说明（ROP / 栈溢出）

> 本文件只解释"每道题的代码在做什么、栈怎么排"，正式实验报告后续再写。
> 环境：Docker `ubuntu:20.04` + `pwntools` + `qemu-user-static`；容器名 `ex2a-pwn`。
> 靶机源码在 `challenges/<题>/<题>.c`，编译见 `scripts/build-challenges.sh`。
> 一键复算偏移：`python3 scripts/measure-offsets.py`；靶机地址：`python3 scripts/probe-gdb.py`。

## 通用栈模型（32 位，cdecl）

栈向低地址增长。函数序言 `push ebp; mov ebp,esp; sub esp,#`。
溢出覆盖的落点固定为：

```
[ buf ... ][ saved ebp ][ 返回地址 ][ arg1 ][ arg2 ]...
   低地址  ------------------------------------->  高地址
```

- 覆盖返回地址 = 控制 `eip`（程序流劫持的入口）。
- 32 位调用约定：被调函数的整数参数放在"返回地址之后"的栈上。所以一次 ROP 的排布永远是
  `[填充][假 saved ebp][函数地址][该函数 ret 之后要执行的地址=下一个 gadget][参数1][参数2]...`
  ——这也是 ret2libc2 里 read@plt 之后紧跟 `0 / dst / 8` 三个参数的原因。
- 本次靶机全部 `-no-pie -fno-stack-protector`，关闭 Canary/PIE，只留 NX，正是课件
  "核心是绕过 NX 用 ROP" 的设定。

各题"填充到返回地址"的字节数（cyclic + core 实测）：
ret2text=24，ret2syscall=24，ret2libc1=20，ret2libc2=20，ret2libc3=28，ret2csu32=28，ret2csu64=24。

---

## 1. ret2text —— 代码段已有现成 shell

靶机 `success()` 里已经写了 `system("/bin/sh")`（`challenges/ret2text/challenge.c`）。
漏洞：`vulnerable()` 用 `gets(s)` 无边界读入。

exp（`exploits/exp_ret2text.py`）只做一件事：把 `vulnerable` 的返回地址覆盖成 `success` 入口。

```
payload = "A"*24 + p32(fake_ebp=main) + p32(success)
```

`ret` 落到 `success` → 直接执行 `system("/bin/sh")`。
成功标志：日志出现 `[+] ret2text GOT SHELL`。

## 2. ret2libc1 —— 自带 system@plt 与 "/bin/sh"

靶机同时提供了 `system@plt`（0x8049090）和字符串 `"/bin/sh"`（.rodata），等于 libc 地址已给好。
32 位 `system` 的参数就在"返回地址之后"，所以：

```
payload = "A"*20 + p32(saved_ebp) + p32(system@plt) + p32("/bin/sh") + p32(exit)
```

`ret→system@plt`，system 取返回地址后的 `"/bin/sh"` 作参数。
成功标志：`uid=0(root)`。

## 3. ret2libc2 —— 无 system/无字符串，先泄漏再打

靶机只导入 `puts@plt`、`read@plt`，既没 system 也没 "/bin/sh"，`main` 会再次调用 `vulnerable`（可多轮）。
用 pwntools `ROP` 类自动处理"函数/返回地址/参数"顺序，避免手写错位：

- 第①轮 `rop.call(puts@plt, [got[puts]])`：把 libc 里 `puts` 的真实地址打到屏幕，再 `rop.call(main)` 回去。
  `libc_base = leak - libc.symbols['puts']`。
- 第②轮 `rop.call(libc_base+system, [libc_base+"/bin/sh"])`：得到 shell。

成功标志：`uid=0(root)`。

## 4. ret2libc3 —— 三次劫持，靠 GOT 泄漏 libc

同 libc2 思路，但 `"/bin/sh"` 要从 libc 里找。要点：`got[puts]` 在 main 第一次调用 puts 后已被
延迟绑定解析成 libc 真实地址，所以泄漏它最直接。
`exploits/exp_ret2libc3.py`：`puts@got` 泄漏 → `libc_base` → `system(libc_base + "/bin/sh")`。
成功标志：`uid=0(root)`。

## 5. ret2syscall —— 只有 read，用 int 0x80 直接陷入内核

靶机仅导入 `read`，没有 puts/system。我们在 `asm_helper.S` 里钉了一段 `popal; nop; nop; int 0x80`。
`popal` 能一次性把栈上 8 个 dword 灌进 `edi..eax`，正好凑齐 `execve` 的三个参数寄存器 + 系统调用号。

单条链、两次劫持（`exploits/exp_ret2syscall.py`）：

1. `ret → read@plt(0, DST, 8)`：把第二段输入里的 `"/bin/sh\0"` 写进可写的 `.data`(0x804c018)。
2. read 返回后 `ret → popal; int 0x80`：此时 `ebx=DST("/bin/sh"), ecx=0, edx=0, eax=0xb`，`int 0x80` 触发
   `execve`。因为 read 的入参还留在栈上，popal 会把它们当作前几个寄存器弹入，链里已按此对齐填好。

成功标志：`uid=0(root)` + `ret2syscall_GOT_SHELL`。

## 6. ret2shellcode —— 需要一段 rwx 内存

靶机以 `-z execstack` 链接（`readelf -lW` 可见 `PT_GNU_STACK = RWE`），且 `vulnerable()`
会打印栈上 `buf` 地址，于是把 shellcode 放到栈上再 `ret` 过去执行。

脚本 `exploits/exp_ret2shellcode.py` 的做法：
1. 第一轮 `fgets` 让靶机打印栈上 `buf` 地址（模拟"存在一段已知的可执行内存"）。
2. shellcode(32B) 大于 buf→EIP 槽的间距，因此把 shellcode 拆在返回地址两侧，
   `ret` 指向返回地址之后的那半段。
3. `strstr(buf,"sh")` 会拦下含 "sh" 的输入，而 `"/bin/sh"` 的机器码含 `73 68`。
   做法：栈上先放 `"/bin/AAB"`，运行时两次 XOR 把 `'A'->'s'`、`'B'->'h'`，
   第 8 字节写 0 作字符串结尾。

### 实机上的关键发现（可直接作为报告的防护分析）

在 192.168.10.1（Ubuntu 22.04 / kernel 6.8）上查 `/proc/<pid>/maps`：

```
0804c000-0804d000 rw-p ...   ← .bss（含 buf2）：可写但【不可执行】
ffd4f000-ffd70000 rwxp ...   ← [stack]：因为 -z execstack，整段栈是 rwx
```

这正好把课件两页内容串起来：**NX 让数据段不可执行，`execstack` 只把栈放开**，
所以跳 `buf2` 一定 SIGSEGV，跳栈上的 `buf` 才可能成功。

调试过程中确认的两个坑，值得写进报告：
- `leave` 会把 `rsp` 设成被覆盖后的 `ebp`，再 `pop ebp` 才取返回地址；所以
  **EIP 槽在 `buf+18`**，而 `ret` 之后 `esp` 落在 `buf+22` —— 跳转目标要按这个算。
- 32 位 `mov eax, 4` 编码是 `b8 04 00 00 00`，含 `\x00`；shellcode 被 EIP 槽切开时，
  后半段的起点必须落在指令边界上，否则会执行到"半条指令"
  （实测 `mov al,4` 被截断会让 eax 变成栈上残留值 0x204，syscall 直接失败）。

## 7. 选做：ret2csu —— 借 __libc_csu_init 传寄存器参数（64 位）

64 位参数走寄存器（rdi/rsi/rdx），光覆盖返回地址传不了参。编译器生成的
`__libc_csu_init` 里藏了两段互补 gadget（`objdump` 实测 glibc-2.31）：

```
POP_RBX: pop rbx; pop rbp; pop r12; pop r13; pop r14; pop r15; ret
CALL:    mov rdx,r14; mov rsi,r13; mov edi,r12d; callq *(%r15,%rbx,8)
```

注意 glibc-2.31 的调用式是 `*(%r15,%rbx,8)`，不是老笔记里的 `*%r12`。
约束：`rbx=0`、`rbp=1` 让循环只跑一次；`r15` 放 GOT 槽地址。
（本次 gcc 9.4 构建实测 `POP_RBX=0x4012ba`、`CALL=0x4012a0`；换编译器要重算，
脚本每次用 `objdump` 现取，不写死。）

链（`exploits/exp_ret2csu64.py`）：
1. csu 调 `puts(got[read])` → 泄漏 libc 基址，运行时算 `system` 与 `pop rdi;ret`。
2. csu 调 `read(0, .bss, 8)` 把 `"/bin/sh"` 写进低地址 `.bss`
   （`mov %edi` 只取 32 位，所以 system 的参数必须是 <4GB 的地址）。
3. 同一轮链里再 csu 调 `read(0, &got[read], 8)` 把 `system` 写回 `got[read]`；
   紧接着 `ret` 修 16 字节对齐 → `pop rdi;ret`(.bss) → `read@plt`（此时已被改写成 `system`）。
4. 每轮链尾回到 `vulnerable` 而不是 `main`：回 `main` 会再跑一遍 `init()/setvbuf`，
   上一轮链长把栈对齐挪了 8 字节，`setvbuf` 里的 SSE 指令直接 SIGSEGV。
   这也是早期版本"能起 sh 但 marker 与残留字节打架"的真正原因。

结果：稳定 `uid=0(root)` + `ret2csu_GOT_SHELL`。

### 版本兼容说明（做这题必须先确认）

`__libc_csu_init` 是老 gcc/crt 的产物。实测：

| 机器 | gcc / glibc | `__libc_csu_init` | i386 libc 是否导出 `system` |
|---|---|---|---|
| 本机容器 | gcc 9.4 / glibc 2.31 | 存在 | 是（弱符号，`nm -D` 默认不显示，要用 `objdump -T`） |
| 192.168.10.1 | gcc 11.4 / glibc 2.35 | **不存在**（`nm` 查无此符号） | 是（GLIBC_2.0） |

所以：
- ret2csu 要在 **gcc ≤ 10 / glibc ≤ 2.31** 的环境演示（本机容器已复现成功）；
  实机上要么装 `gcc-9`，要么改讲 `ret2syscall` 的"寄存器/参数填充"等价思路。
- 另外提醒：`system` 从 glibc 2.34 起在 **x86-64** 上已不再导出，
  写报告时值得引用这一点解释"为什么有的环境 ret2libc 打不通"。

## 实机运行方式（192.168.10.1）

```bash
ssh 192.168.10.1                 # 密钥认证，用户 cyberploughman
cd ~/ex2a
export PYTHONPATH=$HOME/ex2a/exploits
python3 exploits/exp_ret2text.py        # 其余同理：ret2syscall / ret2libc1..3
```

实机已装：`build-essential gcc-multilib g++-multilib libc6-dev-i386 gdb binutils file python3-venv`
（都是 Ubuntu 标准包，未改任何系统配置；全局 ASLR 保持为 2，泄漏类 exp 本来就不依赖关 ASLR）。
容器版环境保留在 `docker/`，用于需要 glibc 2.31 的题（ret2csu）。

## 复算工具

```bash
bash scripts/build-challenges.sh      # 编译全部靶机
python3 scripts/measure-offsets.py    # gdb + cyclic 复算每题填充长度
python3 scripts/probe-gdb.py          # 泄漏/PLT/GOT/段地址一览
```

仓库：https://github.com/NaughtyNetizen/ex2a-rop-stack
