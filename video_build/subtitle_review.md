# 演示视频字幕评估与修订稿

评估对象：`video_build/`（capture.json 真实运行记录 + render.py 分镜 + narration.py 配音）
成片：`ex2a_play.mp4`，1600×900 / 25fps / **184.8 秒（3 分 05 秒）**，AAC 音轨

---

## 一、需要修改的地方

### A. 与画面不一致 / 表述不准确（必改）

| # | 位置 | 问题 | 修订 |
|---|---|---|---|
| 1 | `ls` 段字幕 | 说"目录里有靶机源码、exploit、**报告**和逐题证据日志"，但画面 `ls` 输出只有 `NOTES.md RESULT-2A.md challenges docker exploits output scripts sysroot`，**没有报告目录** | 改为"靶机源码、exploit 脚本、构建与测量脚本、逐题证据日志" |
| 2 | `src` 段字幕 | 写"system 和 **bin sh**"，与画面的 `/bin/sh` 不一致，也不自然 | 写 `system("/bin/sh")` |
| 3 | `ret2text` 字幕 2 | "固定字符串加 **GOT SHELL** 标记"——GOT SHELL 是脚本自定义标记，容易被误读成 GOT 表 | 改为"成功标记 GOT SHELL" |
| 4 | `build` 段字幕 | "关掉 PIE 和 Canary，**保留 NX**"与下一段 checksec 的"除 ret2shellcode 外 NX 全部打开"重复且局部冲突（ret2shellcode 的 NX 是 off） | 改为"NX 默认打开"，NX 的例外留给 checksec 段讲 |
| 5 | `ret2syscall` 字幕 3 | "**静态推算**二十八，实测二十四才命中"与画面不符：`offset=28` 来自脚本的 cyclic 实测，候选自检是 24 命中 | 改为"偏移由脚本自检：候选里 24 命中" |
| 6 | `ret2csu64` 字幕 | 四步链只讲了三步，漏掉"把 `/bin/sh` 写进 `.bss`"（画面有 `bss=0x404060`） | 字幕 3 补上这一步 |
| 7 | `maps` 段字幕 | "只有栈是 **rwx**"——画面是 `[stack] rwxp` | 写 `rwxp` |
| 8 | `ret2shellcode` 字幕 2 | "自修改补丁把指令本身改坏了"是**分析结论**，画面只显示五个候选全部失败 | 拆开：先讲画面事实（五个候选全失败），归因单独一条并注明"详见报告" |
| 9 | `card_diagram` 要点 2 | "saved ebp 槽要给合法可读值"过于绝对（`pop ebp` 不解引用，只有后续再 `leave` 或用 `[ebp+…]` 访存才需要） | 改为"若后续还要用 ebp 访存或再执行 leave，这个槽要填合法地址" |
| 10 | `card_section_shellcode` 副标题 | "这条靶机把它堵死了"读起来别扭 | 改为"这道靶机把这条路堵死了" |
| 11 | `card_intro` 字幕 | "实验**二**A"与卡片标题"实验 2A"不一致 | 统一写"实验 2A" |

### B. 术语不统一（必改）

1. **数字**：字幕里混用汉字数字（二十四 / 二十八 / 三十二位 / 六十四位）。统一改成阿拉伯数字（24 / 28 / 32 位 / 64 位）——配音由 TTS 读，仍会读成"二十四"，字幕更规范。
2. **`/bin/sh`**：不要写成 "bin sh"。
3. **段错误 / SIGSEGV**：首次出现写"段错误（SIGSEGV）"，后文统一用"段错误"。
4. **popal / popa**：画面脚本输出是 `popal=0x804921c`，报告用 `popa`。字幕统一 `popal`，首次出现括注"（即 popa）"。
5. **ret2csu / ret2csu64**：场景标签、章节卡、字幕统一写 `ret2csu64`。
6. **"拿到 shell"**：把"shell 已经起来""root shell 到手"统一成"拿到 shell"。
7. **`__libc_csu_init`**：字幕首次出现写全名，之后用 csu。

### C. 节奏与时长（建议，不改结构）

- **总长 3 分 05 秒偏紧**。ret2text、ret2libc1 实际耗时只有 0.27s / 0.22s，画面不到半秒就刷完，观众只能靠字幕补。建议：把命令打字速度从 `cps = 0.044 / 0.054` 放慢到 `0.06`，或在输出结束后多停 0.6–1.0 秒（当前是 `clear_sub(0.8)` + `0.3`）。改完总长约 3 分 30 秒到 4 分钟，更从容。
- **多条字幕的时间分配**：`build_events` 里第 2 条及以后按输出进度均分（`off * i / len(subs_txt)`），输出很快时会被 `apply_shift` 推到第一条配音结束之后，结果是**字幕讲到第二步、画面早已刷完**（ret2libc2 段最明显）。建议改成"上一条配音结束时刻"，或直接放在输出结束时刻。
- **单条字幕长度**：最长的是 `card_diagram`（60+ 字，渲染成两行）和 ret2syscall 字幕 3。建议单条 ≤ 28 字，保证一屏一行。
- 卡片时长（intro 9s / diagram 14s / section 5.5s / summary 18s / closing 8s）与配音量匹配，保持即可。
- 字幕与配音不会重叠（`apply_shift` 保证每条 ≥ 配音时长 + 0.32s），这一点没问题。

### D. 与报告不一致（需你决定）

1. **ret2csu64**：视频这次运行回显了 `uid=0(root)` 和 `ret2csu_GOT_SHELL`；报告 §5 现在写的是"没有稳定出现 `uid=`"（基于另一份截图）。两边需要统一，建议报告改为"容器运行回显 `uid=0(root)`；早期日志中该回显不稳定"。
2. **地址差异**：视频是实机构建（`success=0x80491a6`、`system@plt=0x8049070`、`dst=0x804c018`、`libc_base=0xf66c5000 / 0xe9d4f000`），报告正文引用的是容器构建的地址。地址本身由脚本运行时解析，但报告写了具体数值，建议加一句"视频为实机构建，地址随构建与 ASLR 变化"。

---

## 二、修订后的视频稿

> 保持原有主题、结构、风格：场景顺序、卡片、配色、配音方式全部不变，只改字幕文本与两处卡片文案。

| # | 场景 | 视频内容（画面） | 修订后字幕 |
|---|---|---|---|
| 0 | 开场卡 9s | 标题《软件与系统安全》实验 2A / 副标题 / 姓名学号 / 题名 / 环境 / GitHub | 软件与系统安全实验 2A：基于栈溢出的 ROP 利用，演示者王文浩。 |
| 1 | ssh | PowerShell 敲 `ssh cyberploughman@192.168.10.1`，切到 bash 提示符 | 先用 ssh 从 Windows 登录实验用的 Ubuntu 靶机 |
| 2 | cd | `cd ~/ex2a && pwd` → `/home/cyberploughman/ex2a` | 仓库在 home 目录下的 ex2a |
| 3 | ls | 列出 NOTES.md / RESULT-2A.md / challenges / docker / exploits / output / scripts / sysroot | 目录里有靶机源码、exploit 脚本、构建与测量脚本、逐题证据日志 |
| 4 | build | `sed` 打印 build-challenges.sh：`gcc … -no-pie -fno-stack-protector -O0` | 靶机统一用 gcc 编译：关掉 PIE 和 Canary，NX 默认打开 |
| 5 | aslr | `uname -sr` + `randomize_va_space = 2` | 系统 ASLR 保持开启，randomize_va_space = 2 |
| 6 | checksec | 七行防护表（ret2shellcode 的 NX 为 off，其余 on；PIE off；Canary no；RELRO Partial） | ① 除 ret2shellcode 外，其余六题的 NX 全部打开<br>② Canary 和 PIE 一律关闭，RELRO 都是 Partial |
| 7 | 载荷排布卡 14s | 六个方框（填充 24B / saved ebp / 函数地址 / 返回地址槽 / 参数 1 / 参数 2）+ 溢出方向 + 三条要点 | 32 位的载荷排布：先填充，再覆盖 saved ebp，然后是函数地址、它的返回地址，最后才是参数。顺序错了，参数会被当成返回地址弹走。 |
| 8 | src | `sed` 打印 challenge.c：`success()` 里 `puts` / `system("/bin/sh")` / `exit(0)`；`vulnerable()` 里 `char s[12]; gets(s)` | success() 里已经写好 system("/bin/sh")，只是从未被调用 |
| 9 | ret2text | 跑 exp_ret2text.py：`success = 0x80491a6, offset = 24` → `You Hava already controlled it.` → `[+] ret2text GOT SHELL` | ① 填充 24 字节，saved ebp 填 main，返回地址改成 success<br>② 固定字符串加成功标记 GOT SHELL，说明已经拿到 shell |
| 10 | ret2libc1 | 跑 exp_ret2libc1.py：`offset = 20, system@plt = 0x8049070, /bin/sh = 0x804a008` → `uid=1000(cyberploughman)` → `GOT SHELL` → `exit code 10` | ① 这一题自带 system@plt 和 /bin/sh 字符串<br>② 把栈上三个槽的顺序放对，就能直接拿到 shell |
| 11 | ret2libc2 | 跑 exp_ret2libc2.py：`puts=0xf6737810 libc_base=0xf66c5000` → `uid=1000(…)` → `GOT SHELL` → `exit code -11` | ① 二进制里既没有 system，也没有 /bin/sh<br>② 先用 puts 泄漏 libc 基址，第二轮再劫持到 system |
| 12 | ret2libc3 | 跑 exp_ret2libc3.py：`puts=0xe9dc1810 libc_base=0xe9d4f000` → 第二次 `Hello, ret2libc3` → `uid=1000(…)` → `GOT SHELL` → `exit code -11` | ① 这题换成 gets 输入，填充 28 字节<br>② 同样先泄漏再劫持；第二次出现 Hello, ret2libc3，说明链尾回到了 main |
| 13 | ret2syscall | 跑 exp_ret2syscall.py：`offset=28 read@plt=0x8049050 popal=0x804921c dst=0x804c018` → `offset 24 -> 成功` → `uid=1000(…)` → `ret2syscall_GOT_SHELL` | ① 靶机只导入了 read，没有 puts 也没有 system<br>② 用 popal（即 popa）加 int 0x80 直接构造 execve<br>③ 偏移由脚本自检：候选里 24 命中 |
| 14 | 章节卡 5.5s | 中级选做：ret2csu64；POP_RBX / CALL 两段 gadget；rbx=0、rbp=1 | 接下来是中级选做，ret2csu64。 |
| 15 | ret2csu64 | `docker run … ex2a-pwn python3 exploits/exp_ret2csu64.py` → `csu: pop_rbx=0x4012ba call=0x4012a0 vuln=0x4011dd bss=0x404060` → `read=… libc_base=… system=…` → `uid=0(root)` → `ret2csu_GOT_SHELL` → `exit code -11` | ① 64 位参数走寄存器，光覆盖返回地址传不了参<br>② 借 __libc_csu_init 的两段 gadget，把栈槽分发进 rdi、rsi、rdx<br>③ 先泄漏 read 算出 libc 基址，把 /bin/sh 写进 .bss，再把 GOT 里的 read 改写成 system<br>④ uid=0(root)，拿到 root shell |
| 16 | 章节卡 5.5s | 附：ret2shellcode（未通过）；.bss rw-p / [stack] rwxp / strstr 过滤 sh | 最后一题 ret2shellcode，没能打通，现场保留。 |
| 17 | maps | show-maps.py：`buf2: 0x804c060`、`buffer: 0xff8d7596`、`.bss` 段 `rw-p`、`[stack] rwxp` | ① 先看内存映射：.bss 段是 rw-p，可写不可执行<br>② 只有栈是 rwxp，所以跳 .bss 一定会段错误（SIGSEGV） |
| 18 | ret2shellcode | 跑 exp_ret2shellcode.py：`shellcode = 32B，不含 'sh'` → 候选间距 22 / 24 / 20 / 18 / 26 全部 `exit code -11` → `所有候选间距都没能跳到栈上 shellcode` | ① 两处输入都被 strstr 过滤 sh，shellcode 只能用寄存器算术拼出来<br>② 五个候选间距全部失败；自修改补丁与指令重叠是主因，详见报告 |
| 19 | 结果汇总卡 18s | 七行表格（六行 OK 拿到 shell，ret2shellcode 为 NG 未通过）+ 页脚 | 七道题里六道拿到 shell，只有 ret2shellcode 停在段错误。失败的现场没有剪掉。 |
| 20 | 片尾卡 8s | 谢谢 / GitHub 链接 / `python3 exploits/exp_<题名>.py 逐题复现` / 姓名学号 | 源码、证据日志和复现脚本都在仓库里，演示到此结束。 |

### 同步修订的卡片文案

- `card_diagram` 要点 2：`leave 会把 saved ebp 弹进 ebp；若后续还要用 ebp 访存或再执行 leave，这个槽要填合法地址`
- `card_section_shellcode` 副标题：`把 shellcode 放进可执行内存再跳过去——这道靶机把这条路堵死了`
- `SECTION_TITLES["ret2csu"]`：`中级选做：ret2csu64`（与字幕、画面统一）
- `SUMMARY_ROWS` ret2shellcode 行：`strstr 过滤 + 五个候选间距全 SIGSEGV`（表格里只写事实，归因放在字幕和报告）

---

## 三、可直接替换的代码块

替换 `render.py` 里的 `SCENES` 与 `CARD_NARR`（其余不动）：

```python
SCENES = [
    ("card_intro", 9.0, None),
    ("ssh", None, "登录靶机", ["先用 ssh 从 Windows 登录实验用的 Ubuntu 靶机"]),
    ("term", "cd", "环境", ["仓库在 home 目录下的 ex2a"]),
    ("term", "ls", "环境", ["目录里有靶机源码、exploit 脚本、构建与测量脚本、逐题证据日志"]),
    ("term", "build", "环境", ["靶机统一用 gcc 编译：关掉 PIE 和 Canary，NX 默认打开"]),
    ("term", "aslr", "环境", ["系统 ASLR 保持开启，randomize_va_space = 2"]),
    ("term", "checksec", "环境",
     ["除 ret2shellcode 外，其余六题的 NX 全部打开", "Canary 和 PIE 一律关闭，RELRO 都是 Partial"]),
    ("card_diagram", 14.0, None),
    ("term", "src", "ret2text", ["success() 里已经写好 system(\"/bin/sh\")，只是从未被调用"]),
    ("term", "ret2text", "ret2text",
     ["填充 24 字节，saved ebp 填 main，返回地址改成 success",
      "固定字符串加成功标记 GOT SHELL，说明已经拿到 shell"]),
    ("term", "ret2libc1", "ret2libc1",
     ["这一题自带 system@plt 和 /bin/sh 字符串", "把栈上三个槽的顺序放对，就能直接拿到 shell"]),
    ("term", "ret2libc2", "ret2libc2",
     ["二进制里既没有 system，也没有 /bin/sh", "先用 puts 泄漏 libc 基址，第二轮再劫持到 system"]),
    ("term", "ret2libc3", "ret2libc3",
     ["这题换成 gets 输入，填充 28 字节",
      "同样先泄漏再劫持；第二次出现 Hello, ret2libc3，说明链尾回到了 main"]),
    ("term", "ret2syscall", "ret2syscall",
     ["靶机只导入了 read，没有 puts 也没有 system",
      "用 popal（即 popa）加 int 0x80 直接构造 execve",
      "偏移由脚本自检：候选里 24 命中"]),
    ("card_section_csu", 5.5, None),
    ("term", "ret2csu64", "ret2csu",
     ["64 位参数走寄存器，光覆盖返回地址传不了参",
      "借 __libc_csu_init 的两段 gadget，把栈槽分发进 rdi、rsi、rdx",
      "先泄漏 read 算出 libc 基址，把 /bin/sh 写进 .bss，再把 GOT 里的 read 改写成 system",
      "uid=0(root)，拿到 root shell"]),
    ("card_section_shellcode", 5.5, None),
    ("term", "maps", "ret2shellcode",
     ["先看内存映射：.bss 段是 rw-p，可写不可执行", "只有栈是 rwxp，所以跳 .bss 一定会段错误（SIGSEGV）"]),
    ("term", "ret2shellcode", "ret2shellcode",
     ["两处输入都被 strstr 过滤 sh，shellcode 只能用寄存器算术拼出来",
      "五个候选间距全部失败；自修改补丁与指令重叠是主因，详见报告"]),
    ("card_summary", 18.0, None),
    ("card_closing", 8.0, None),
]

CARD_NARR = {
    "card_intro": "软件与系统安全实验 2A：基于栈溢出的 ROP 利用，演示者王文浩。",
    "card_diagram": "32 位的载荷排布：先填充，再覆盖 saved ebp，然后是函数地址、它的返回地址，最后才是参数。"
                    "顺序错了，参数会被当成返回地址弹走。",
    "card_section_csu": "接下来是中级选做，ret2csu64。",
    "card_section_shellcode": "最后一题 ret2shellcode，没能打通，现场保留。",
    "card_summary": "七道题里六道拿到 shell，只有 ret2shellcode 停在段错误。失败的现场没有剪掉。",
    "card_closing": "源码、证据日志和复现脚本都在仓库里，演示到此结束。",
}
```

> 重新渲染后配音会按新文本重新合成（`narration.synth` 按文本 md5 缓存，文本变了就会重新请求 Edge TTS），请确认网络可用。
