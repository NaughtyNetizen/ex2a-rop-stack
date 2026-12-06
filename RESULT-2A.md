# 实验 2A 结果记录（参考资料，非正式报告）

- 实验名称：基于栈溢出的 ROP 利用
- 姓名 / 学号：王文浩 / 202649210129088
- 完成日期：2026-12-02
- 代码仓库：https://github.com/NaughtyNetizen/ex2a-rop-stack （private，提交后可按要求转 public）
- 逐题代码说明见同目录 `NOTES.md`

## 1. 实验环境

| 项 | 值 |
|---|---|
| 主要实机 | 192.168.10.1，Ubuntu 22.04.5 LTS，kernel 6.8.0-138-generic |
| 编译器 / libc | gcc 11.4.0 / glibc 2.35（`/lib32/libc.so.6`） |
| 辅助环境 | Docker `ubuntu:20.04`（gcc 9.4 / glibc 2.31），用于需要老 crt 的题目 |
| 工具 | pwntools、ROPgadget、gdb、checksec(readelf) |

靶机统一编译参数：`-m32 -no-pie -fno-stack-protector -O0`（仅关闭 PIE 与 Canary，保留 NX），
`ret2shellcode` 额外加 `-z execstack`。与课件"仅开启 NX 是常规攻击靶机设定"一致。

## 2. 结果汇总

| # | 题目 | 技术要点 | 结果 | 运行位置 |
|---|---|---|---|---|
| 1 | ret2text | 代码段已有 `system('/bin/sh')`，只覆盖返回地址 | 成功起 shell | 实机 |
| 2 | ret2syscall | 无 puts/system，用 `popal; int 0x80` 直接构造 execve | 成功，`uid=1000` | 实机 |
| 3 | ret2libc1 | 自带 `system@plt` + `"/bin/sh"`，32 位栈传参 | 成功起 shell | 实机 |
| 4 | ret2libc2 | 无 system/无字符串，`puts@got` 泄漏 libc 再打 | 成功，`uid=1000` | 实机 |
| 5 | ret2libc3 | 三次劫持，靠已解析的 GOT 项泄漏 libc 基址 | 成功，`uid=1000` | 实机 |
| 6 | ret2csu（中级选做） | 借 `__libc_csu_init` 给 rdi/rsi/rdx 赋值 | 成功起 `/bin/sh` | 容器(gcc-9) |
| 7 | ret2shellcode | shellcode 写入 rwx 区域后跳转执行 | 未完成，见 §5 | — |

课堂要求的"复现 4~5 种"已满足（实机 5 种），选做中级 ROP 一题亦已打通。

## 3. 关键地址与偏移（取自 `output/evidence-*.log`）

| 题目 | 填充长度 | 关键 gadget / 地址（实机 gcc-11 构建） |
|---|---|---|
| ret2text | 24 | `success = 0x080491a6`（内含 puts + system + exit） |
| ret2syscall | 24（脚本自检得到；静态推算给 28，不可信） | `read@plt = 0x08049050`，`popal;int0x80 = 0x08049189`，`.data = 0x0804c018` |
| ret2libc1 | 20（实机扫描确定） | `system@plt = 0x08049070`，`"/bin/sh" = 0x0804a008` |
| ret2libc2 | 20 | 泄漏 `puts = 0xf0a1f810` → `libc_base = 0xf09ad000` |
| ret2libc3 | 28 | 泄漏 `puts = 0xf361a810` → `libc_base = 0xf35a8000` |
| ret2csu64 | 24 | `pop rbx…r15 = 0x4012ba`，`call *(%r15,%rbx,8) = 0x4012a0`（运行时 objdump 现取） |

注意两点，写报告时值得强调：
1. libc 基址每次运行都不同（实机 `randomize_va_space=2`，全局 ASLR 未关闭），
   所以泄漏必须在 exploit 运行时完成，不能预先算好常量。
2. 同一份源码在容器（gcc 9.4）与实机（gcc 11.4）下栈槽位置会差 4~8 字节，
   静态从反汇编推算填充长度不可靠 —— 实测 ret2syscall 推算 28、真正可用 24。
   exploit 里应现场实测或做候选自检。

## 4. 32 位 ROP 的通用排布

```
低地址                                                      高地址
[ 填充到 saved ebp ][ saved ebp ][ 函数地址 ][ 该函数的返回地址 ][ 参数1 ][ 参数2 ] ...
```

要点（实验里踩过的坑）：
- 参数紧跟"函数地址之后的返回地址"，顺序错了就会把参数当成返回地址（libc1 初版即栽在这里）。
- `leave` 会先把被覆盖的 ebp 读进寄存器，所以 saved ebp 槽要给一个合法可读地址。
- libc 里 `system` 是弱符号，`nm -D` 默认看不到，要用 `objdump -T` 确认。

## 5. 防护机制观察（可直接进报告）

在实机 `ret2shellcode` 进程上查 `/proc/<pid>/maps`：

```
0804c000-0804d000 rw-p   ← .bss（含 buf2）：可写但不可执行
ffd4f000-ffd70000 rwxp   ← [stack]：因为 -z execstack，整段栈可执行
```

结论：**NX 让数据段不可执行，`execstack` 只放开栈**。因此跳 `.bss` 必然 SIGSEGV，
跳栈上的缓冲区才可能成功 —— 与课件 NX 一页的说明完全对应。

另外两个值得写进报告的发现：
1. 本机（Windows + WSL2 内核）即使 `PT_GNU_STACK = RWE`，内核仍实际拒绝栈执行；
   同一份二进制在 Ubuntu 实机上 `[stack]` 就是 `rwxp`。说明"能不能执行栈上代码"最终由内核策略决定，
   编译期参数只是请求。
2. `system` 自 glibc 2.34 起在 x86-64 上不再导出，但 i386 仍保留（弱符号）。
   这解释了为什么同一套 ret2libc 脚本换个 libc 版本就打不通。
3. `__libc_csu_init` 是老 gcc/crt 的产物，gcc-11 已不再生成，所以 ret2csu 必须在
   gcc ≤ 10 / glibc ≤ 2.31 环境演示。

## 6. ret2shellcode 未完成的原因（记录，便于后续补做）

已确认：EIP 槽位于 `buf+22`，`leave;ret` 之后 `esp = buf+26`，栈可执行。

未解决：`"/bin/sh"` 的字节必须横跨"返回地址槽"区域，而我用做占位再运行时 XOR 的字节
（`'/'`、`'K'`）恰好落在紧随其后的 tail 指令操作码上，打补丁时把 shellcode 自身改坏了
（gdb 中表现为 `ebx = 0x90909090`、执行流落到填充区）。

下一步可行做法：把字符串与代码分离 —— 用 pwntools 的 XOR 编码器把完整 shellcode
（含 `"/bin/sh\0"`）作为一段连续数据放在槽之后的干净区域，解码桩单独排布；
或者把靶机的可执行缓冲区改到真正 rwx 的映射里，避免代码/数据混排冲突。

## 7. 复现命令
```bash
ssh 192.168.10.1
cd ~/ex2a
bash scripts/build-challenges.sh
export PYTHONPATH=$HOME/ex2a/exploits
python3 exploits/exp_ret2text.py         # 同理 ret2syscall / ret2libc1..3
python3 scripts/measure-offsets.py       # 复算各题填充长度
```

容器版（ret2csu）：`docker compose -f docker/docker-compose.yml up -d --build`
后进容器执行同名脚本。

## 8. 修订记录（2026-12-06）

1. **ret2csu64 链修好**：原版链尾 `ret` 回 `main`，`main` 会再跑一遍 `init()/setvbuf`，
   而上一轮链长把栈对齐挪了 8 字节，`setvbuf` 里的 SSE 指令直接 SIGSEGV —— 这是早期
   "起了 `sh` 但 marker 与残留字节打架"的根因。现改为链尾回 `vulnerable`，并用 csu 的
   `read(0, dst, n)` 三参调用完成 `.bss` 与 `got[read]` 的两次写入，稳定拿到
   `uid=0(root)` + `ret2csu_GOT_SHELL`。gadget 地址改为运行时 `objdump` 现取。
2. **ret2shellcode 脚本加固**：`try_ret` 用 `try/except/finally` 兜住进程被 SIGSEGV
   带走后的 `EOFError`，候选间距会全部试完再报 `[!]`，结论不变（仍未打通）。
3. **靶机重新构建**：带 `.S` 的目标补 `-Wl,-z,noexecstack`，`ret2csu64` 不再用
   `-z execstack`，于是除 `ret2shellcode` 外 `checksec` 里 NX 全部为 on，与课件
   "只关 PIE 与 Canary" 的设定一致。
4. 演示视频：`王文浩_202649210129088_ex2A_play.mp4`（3 分 05 秒，Windows Terminal 界面 +
   Edge 神经网络语音配音）。视频是"真实输出重放"：先在靶机上按分镜跑一遍并记录逐行输出与时间戳，
   再渲染成动画；生成脚本在 `video_build/`（`capture_remote.py` → `render.py`），
   每一行输出都能在 `output/evidence-*.log` 中对上。
