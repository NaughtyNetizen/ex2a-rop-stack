#!/usr/bin/env python3
"""把 capture.json 里的真实运行记录渲染成演示视频（mp4）。

界面按本机 Windows Terminal 托管 cmd.exe 的样子画：标题栏 + 标签页，先在 cmd 里
ssh 登录靶机，之后所有命令都在 SSH 会话里执行。命令逐字符敲出，输出行来自靶机上
真实跑出来的 stdout/stderr，节奏按真实耗时缩放；底部叠加中文字幕，并配有中文配音。

用法:
  python render.py                 # 成片 ex2a_play.mp4（含配音）
  python render.py --preview 12,52 # 只出几张静帧检查排版
"""
import argparse
import json
import os
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import narration

W, H = 1600, 900
FPS = 25
HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------- Windows Terminal 配色（Campbell） ----------------
BG = (12, 12, 12)
WIN = (12, 12, 12)
TITLEBAR = (46, 46, 46)
DIVIDER = (61, 61, 61)
CHROME_FG = (200, 200, 200)
FG = (204, 204, 204)
DIM = (118, 118, 118)
GREEN = (22, 198, 12)
BLUE = (59, 120, 255)
CYAN = (97, 214, 214)
RED = (231, 72, 86)
YELLOW = (193, 156, 0)
WHITE = (242, 242, 242)
ACCENT = (59, 120, 255)
MAGENTA = (136, 23, 152)      # pwntools status [x]
YELLOW_B = (249, 241, 165)    # pwntools warning [!]
ONRED = (197, 15, 31)         # pwntools error 的红底
CUR = (243, 243, 243)
DESK_TOP = (38, 41, 48)
DESK_BOT = (19, 21, 25)

MONO = ImageFont.truetype("C:/Windows/Fonts/CascadiaMono.ttf", 20)
ICON = ImageFont.truetype("C:/Windows/Fonts/CascadiaMono.ttf", 8)
UI = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 16)
UI_CJK = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 16)
CJK = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 26)
CJK_S = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 20)
CJK_XL = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 74)
CJK_L = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 40)
CJK_M = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 30)

WIN_X, WIN_Y = 40, 40
WIN_W, WIN_H = W - 2 * WIN_X, H - WIN_Y - 148
TITLE_H = 50
TAB_X = WIN_X + 39
TAB_TOP = WIN_Y + 9
TAB_BOT = WIN_Y + TITLE_H
PAD = 12
TEXT_LEFT = WIN_X + PAD
TEXT_RIGHT = WIN_X + WIN_W - 18
TEXT_TOP = TAB_BOT + 10
TEXT_BOTTOM = WIN_Y + WIN_H - 10
LINE_H = 24
MAX_LINES = (TEXT_BOTTOM - TEXT_TOP) // LINE_H

_is_cjk = lambda ch: ord(ch) > 0x2E7F and ch != "\ufffd"


PUNCT = "，。、；：！？）】」』》”’"

def wrap_line(s, width, mono=MONO, cjk=CJK_S):
    """按像素宽度折行；遇到中文标点不吃到下一行行首。"""
    out, cur, curw = [], "", 0.0
    for ch in s:
        f = cjk if _is_cjk(ch) else mono
        w = f.getlength(ch) + (0.5 if _is_cjk(ch) else 0)
        if curw + w > width and cur:
            if ch in PUNCT:          # 标点允许轻微超宽，留在本行
                cur += ch
                out.append(cur)
                cur, curw = "", 0.0
                continue
            out.append(cur)
            cur, curw = ch, w
        else:
            cur += ch
            curw += w
    if cur:
        out.append(cur)
    return out or [""]


def draw_mixed(d, x, y, s, color, mono=MONO, cjk=CJK_S):
    i = 0
    while i < len(s):
        run_cjk = _is_cjk(s[i])
        j = i
        while j < len(s) and _is_cjk(s[j]) == run_cjk:
            j += 1
        part = s[i:j]
        f = cjk if run_cjk else mono
        d.text((x, y), part, font=f, fill=color)
        x += f.getlength(part)
        i = j
    return x


CMD_PROMPT = r"C:\Users\Administrator>"
CMD_TITLE = "管理员: C:\WINDOWS\SYSTEM32\cmd.exe"
BASH_USER = "cyberploughman@localhost"

# pwntools 在 tty 下只给前缀符号上色，消息正文保持终端默认色
PWN_PREFIX = {
    "[+]": GREEN,
    "[*]": BLUE,
    "[x]": MAGENTA,
    "[-]": RED,
    "[!]": YELLOW_B,
    "[DEBUG]": RED,
    "[ERROR]": ONRED,
}


def split_prefix(s):
    for pre in PWN_PREFIX:
        if s.startswith(pre + " "):
            return pre, s[len(pre) + 1:]
    return None, s


def prog_base(s):
    """pwntools progress 行的消息主体，用来判断两条输出是不是同一条进度。"""
    pre, rest = split_prefix(s)
    if pre not in ("[x]", "[+]", "[-]"):
        return None
    return rest.split(": ", 1)[0] if ": " in rest else rest


def merge_progress(lines, gaps):
    """progress 在终端里是原地刷新的：同一进度的后续输出标记为替换上一行。"""
    out, prev = [], None
    for line, t in zip(lines, gaps):
        base = prog_base(line)
        out.append((line, t, bool(base and base == prev)))
        prev = base
    return out


def clean_out(s):
    """终端不会回显 C0 控制字符，只保留可见内容。"""
    return "".join(ch for ch in s if ch == "\t" or ord(ch) >= 32 and ord(ch) != 127)


class State:
    def __init__(self):
        self.mode = "term"
        self.shell = "ps"           # ps | bash
        self.scroll = []            # (kind, text, shell)
        self.card = None
        self.card_shown = 0
        self.sub = None
        self.scene_label = ""
        self.path = "~"
        self.tab_title = CMD_TITLE
        self.last_out = 0
        self.noterm = False

    def new_input(self, cont=False):
        self.scroll.append(("input_cont" if cont else "input", "", self.shell))

    def type_char(self, ch):
        if not self.scroll or self.scroll[-1][0] not in ("input", "input_cont"):
            self.scroll.append(("input", "", self.shell))
        k, t, sh = self.scroll[-1]
        self.scroll[-1] = (k, t + ch, sh)

    def enter(self):
        if self.scroll and self.scroll[-1][0] in ("input", "input_cont"):
            k, t, sh = self.scroll[-1]
            self.scroll[-1] = ("cmd_cont" if k == "input_cont" else "cmd", t, sh)

    def output(self, text, replace=False):
        width = TEXT_RIGHT - TEXT_LEFT - 6
        parts = wrap_line(text, width)
        if replace and self.last_out == 1 and self.scroll and self.scroll[-1][0] == "out":
            self.scroll[-1] = ("out", parts[0], self.shell)
            parts = parts[1:]
            self.last_out = 1
        for part in parts:
            self.scroll.append(("out", part, self.shell))
        if parts:
            self.last_out = len(parts)


# ---------------- 分镜 ----------------
# 每个 term 分镜: ("term", seg_id, 场景标签, [字幕 1, 字幕 2])
SCENES = [
    ("card_intro", 9.0, None),
    ("ssh", None, "登录靶机", ["先通过 ssh 从 Windows 登录实验用的 Ubuntu 靶机"]),
    ("term", "cd", "环境", ["进入 home 目录下的 ex2a 仓库"]),
    ("term", "ls", "环境", ["目录包含靶机源码、exploit 脚本、编译脚本与运行日志"]),
    ("term", "build", "环境", ["靶机统一使用 gcc 编译：关闭 PIE 和 Canary，NX 默认开启"]),
    ("term", "aslr", "环境", ["系统 ASLR 保持开启，randomize_va_space = 2"]),
    ("term", "checksec", "环境",
     ["除 ret2shellcode 外，其余六题均开启 NX", "Canary 和 PIE 均关闭，RELRO 为 Partial"]),
    ("card_diagram", 14.0, None),
    ("term", "src", "ret2text", ["success() 中已包含 system(\"/bin/sh\")，但正常执行流不会调用它"]),
    ("term", "ret2text", "ret2text",
     ["填充 24 字节后将 saved ebp 设为 main，返回地址覆盖为 success",
      "输出固定字符串及 GOT SHELL 标记，表明已获取 shell"]),
    ("term", "ret2libc1", "ret2libc1",
     ["该题自带 system@plt 与 /bin/sh 字符串", "把栈上三个槽的顺序放对，就能直接拿到 shell"]),
    ("term", "ret2libc2", "ret2libc2",
     ["二进制里既没有 system，也没有 /bin/sh", "先通过 puts 泄漏 libc 基址，第二轮再劫持执行流至 system"]),
    ("term", "ret2libc3", "ret2libc3",
     ["这题换成 gets 输入，填充 28 字节",
      "同样先泄漏再劫持；第二次输出 Hello, ret2libc3，说明 ROP 链执行完毕后已返回 main"]),
    ("term", "ret2syscall", "ret2syscall",
     ["靶机仅导入了 read，没有 puts 和 system",
      "利用 popa（popal）与 int 0x80 直接构造 execve 系统调用",
      "脚本自动探测偏移量，最终 24 字节命中"]),
    ("card_section_csu", 5.5, None),
    ("term", "ret2csu64", "ret2csu",
     ["64 位程序通过寄存器传参，仅覆盖返回地址无法传递参数",
      "借助 __libc_csu_init 中的两段 gadget，将栈上数据依次写入 rdi、rsi、rdx",
      "先泄漏 read 计算 libc 基址，将 /bin/sh 写入 .bss，再将 GOT 中的 read 改写为 system",
      "uid=0(root)，成功获取 root shell"]),
    ("card_section_shellcode", 5.5, None),
    ("term", "maps", "ret2shellcode",
     ["查看内存映射：.bss 段权限为 rw-p，可写但不可执行", "只有栈是 rwxp，所以跳 .bss 一定会段错误（SIGSEGV）"]),
    ("term", "ret2shellcode", "ret2shellcode",
     ["两处输入均被 strstr 过滤 sh，shellcode 需通过寄存器算术指令动态拼接",
      "五个候选偏移全部失败，主要受自修改代码与指令重叠影响，详细分析见报告"]),
    ("card_summary", 18.0, None),
    ("card_closing", 8.0, None),
]

CMD_BANNER = [
    "Microsoft Windows [版本 10.0.26300.9974]",
    "(c) Microsoft Corporation。保留所有权利。",
    "",
]

SSH_MOTD = [
    "Welcome to Ubuntu 22.04.5 LTS (GNU/Linux 6.8.0-138-generic x86_64)",
    "",
    " * Documentation:  https://help.ubuntu.com",
    " * Management:     https://landscape.canonical.com",
    " * Support:        https://ubuntu.com/pro",
    "",
    " System information as of Mon Dec  7 11:59:04 CST 2026",
    "",
    "  System load:             0.15",
    "  Usage of /:              86.3% of 114.05GB",
    "  Memory usage:            45%",
    "  Swap usage:              6%",
    "  Temperature:             60.0 C",
    "  Processes:               170",
    "  Users logged in:         0",
    "  IPv4 address for wlp2s0: 192.168.3.203",
    "",
    "*** System restart required ***",
    "Last login: Mon Dec  7 11:56:03 2026 from 192.168.10.2",
]

SECTION_TITLES = {
    "环境": "环境与防护机制",
    "ret2text": "基础一：ret2text",
    "ret2libc1": "基础二：ret2libc（1/3）",
    "ret2libc2": "基础三：ret2libc（2/3）",
    "ret2libc3": "基础四：ret2libc（3/3）",
    "ret2syscall": "基础五：ret2syscall",
    "ret2csu": "中级选做：ret2csu64",
    "ret2shellcode": "附：ret2shellcode（未通过）",
}

CARD_NARR = {
    "card_intro": "《软件与系统安全》实验 2A，基于栈溢出的 ROP 利用，演示者王文浩。",
    "card_diagram": "32 位 ROP 的栈布局依次为：填充数据、saved ebp、目标函数地址、返回地址，最后是参数。"
                    "若顺序有误，参数会被当作返回地址弹出。",
    "card_section_csu": "接下来是中级选做部分，ret2csu64。",
    "card_section_shellcode": "未能实现，仅做失败分析。",
    "card_summary": "七道题中六道成功获取 shell，ret2shellcode 触发段错误，执行失败。",
    "card_closing": "源码、运行日志与复现脚本均已上传至仓库，演示到此结束。",
}

SUMMARY_ROWS = [
    ("ret2text", "代码段已有 system(\"/bin/sh\")，只改返回地址", "PASS"),
    ("ret2libc1", "system@plt + \"/bin/sh\"，32 位栈传参", "PASS"),
    ("ret2libc2", "puts@got 泄漏 libc 基址，二次劫持", "PASS"),
    ("ret2libc3", "gets 输入、填充 28，两轮泄漏与劫持", "PASS"),
    ("ret2syscall", "popal; int 0x80 直接构造 execve", "PASS"),
    ("ret2csu64", "csu gadget 发 rdi/rsi/rdx，改写 GOT[read]", "PASS"),
    ("ret2shellcode", "strstr 过滤 + 五个候选间距全 SIGSEGV", "FAIL"),
]


def make_card(kind):
    if kind == "card_intro":
        return {"title": "《软件与系统安全》实验 2A",
                "sub": "基于栈溢出的 ROP 利用",
                "lines": [
                    "王文浩 · 202649210129088",
                    "ret2text / ret2libc×3 / ret2syscall / ret2csu",
                    "Ubuntu 22.04 · gcc 11.4 · glibc 2.35 · pwntools",
                ],
                "footer": "github.com/NaughtyNetizen/ex2a-rop-stack",
                "accent": BLUE}
    if kind == "card_diagram":
        return {"title": "32 位栈溢出 + ROP 的载荷排布",
                "sub": "NX 禁用了数据段执行权限，因此需借用代码段中以 ret 结尾的短指令片段拼接调用逻辑",
                "lines": [
                    "参数必须紧跟在「函数地址之后的返回地址」之后，顺序错误将无法获取 shell",
                    "leave 会将 saved ebp 弹出至 ebp；若后续仍需通过 ebp 访存或再次执行 leave，该位置需填入合法地址",
                    "开启 ASLR 时，先泄漏已解析的 GOT 表项，再反推 libc 基址",
                ],
                "accent": CYAN}
    if kind == "card_section_csu":
        return {"title": "中级选做：ret2csu64", "sub": "64 位寄存器传参，用 __libc_csu_init 补 rdi / rsi / rdx",
                "lines": ["POP_RBX: pop rbx; pop rbp; pop r12; pop r13; pop r14; pop r15; ret",
                          "CALL:    mov rdx,r14; mov rsi,r13; mov edi,r12d; call *(%r15,%rbx,8)",
                          "rbx=0、rbp=1 使循环仅执行一次，直接落至 epilogue"],
                "accent": (188, 140, 255)}
    if kind == "card_section_shellcode":
        return {"title": "附：ret2shellcode（未通过）", "sub": "原计划将 shellcode 写入可执行内存再跳转执行，但该题限制了这一路径",
                "lines": [".bss 为 rw-p：可写不可执行，跳转必触发 SIGSEGV",
                          "[stack] 为 rwxp：-z execstack 仅放开栈权限",
                          "两处输入均被 strstr 过滤 sh，需在运行时还原字符串"],
                "accent": YELLOW}
    if kind == "card_summary":
        return {"title": "结果汇总", "sub": "七道题中六道成功获取 shell，以 uid 回显或成功标记为验证依据",
                "lines": [], "footer": "ret2shellcode 保留失败现场，具体原因与改进方向见报告第 5 节",
                "accent": GREEN}
    if kind == "card_closing":
        return {"title": "谢谢", "sub": "源码、运行日志与复现脚本均位于仓库中",
                "lines": ["github.com/NaughtyNetizen/ex2a-rop-stack",
                          "python3 exploits/exp_<题名>.py 逐题复现"],
                "footer": "王文浩 · 202649210129088 · 实验 2A", "accent": BLUE}
    return {"title": kind, "lines": [], "accent": WHITE}

# ---------------- 时间轴 ----------------
def build_events(cap, ndur):
    segs = {s["id"]: s for s in cap["segments"]}
    st = State()
    events = []
    subs = []           # [start, end, text]
    t = 0.0
    open_sub = [None, 0.0]

    def push(dt, fn):
        nonlocal t
        t += dt
        events.append((t, fn))

    def sub(dt, text):
        push(dt, lambda s=st, t2=text: setattr(s, "sub", t2))
        if open_sub[0] is not None:
            subs.append([open_sub[1], t, open_sub[0]])
        open_sub[0], open_sub[1] = text, t

    def clear_sub(dt):
        sub(dt, None)

    clear_next = False
    for line in CMD_BANNER:
        push(0.0, lambda s=st, l=line: s.output(l))
    for scene in SCENES:
        kind = scene[0]
        if kind == "term" or kind == "ssh":
            if kind == "term":
                _, seg_id, section, subs_txt = scene
                seg = segs[seg_id]
                cmd_lines = seg["cmd"].split("\n")
                noterm = "PWNLIB_NOTERM" in seg["cmd"]
                outs = [(clean_out(l["s"]), l["t"], False) for l in seg["lines"]]
                if not noterm:
                    outs = merge_progress([clean_out(l["s"]) for l in seg["lines"]],
                                          [l["t"] for l in seg["lines"]])
            else:
                _, seg_id, section, subs_txt = scene
                cmd_lines = ["ssh 192.168.10.1"]
                noterm = False
                outs = []
            push(0.0, lambda s=st: setattr(s, "mode", "term"))
            push(0.0, lambda s=st, sec=section: setattr(s, "scene_label", sec))
            push(0.0, lambda s=st, n=noterm: setattr(s, "noterm", n))
            if clear_next:
                push(0.05, lambda s=st: s.scroll.clear())
                clear_next = False
            if subs_txt:
                sub(0.25, subs_txt[0])
            push(0.3, lambda s=st: s.new_input())
            cps = 0.058 if len("".join(cmd_lines)) > 60 else 0.068
            for li, cline in enumerate(cmd_lines):
                if li:
                    push(0.2, lambda s=st: s.new_input(cont=True))
                for ch in cline:
                    push(cps, lambda s=st, c=ch: s.type_char(c))
                if li < len(cmd_lines) - 1:
                    push(0.15, lambda s=st: s.enter())
            push(0.28, lambda s=st: s.enter())
            if kind == "term" and seg_id == "cd":
                push(0.05, lambda s=st: (setattr(s, "path", "~/ex2a"),
                                         setattr(s, "tab_title", BASH_USER + ":~/ex2a")))

            if kind == "ssh":
                # 登录握手 + 切到 bash 会话
                push(0.9, lambda s=st: [s.output(l) for l in SSH_MOTD])
                push(0.35, lambda s=st: (setattr(s, "shell", "bash"),
                                         setattr(s, "tab_title", BASH_USER + ":~")))
                push(0.05, lambda s=st: setattr(s, "scene_label", "环境"))
                push(0.6, lambda: None)
                clear_sub(0.0)
                continue

            items = []
            off = 0.0
            last = 0.0
            for line, stamp, rep in outs:
                off += min(1.5, max(0.13, max(0.0, stamp - last) * 0.68))
                last = stamp
                items.append((off, "out", line, rep))
            for i, txt in enumerate(subs_txt[1:], start=1):
                items.append((off * i / len(subs_txt), "sub", txt, False))
            items.sort(key=lambda p: p[0])
            prev = 0.0
            for when, what, payload, rep in items:
                dt = max(0.0, when - prev)
                prev = when
                if what == "out":
                    push(dt, lambda s=st, x=payload, r=rep: s.output(x, r))
                else:
                    sub(dt, payload)
            clear_sub(1.0)
            push(0.6, lambda: None)
        else:
            dur0 = scene[1]
            card = make_card(kind)
            narr = CARD_NARR.get(kind)
            dur = max(dur0, (ndur.get(narr, 0.0) + 2.4) if narr else dur0)
            if kind.startswith("card_section"):
                clear_next = True
            push(0.0, lambda s=st, c=card: (setattr(s, "mode", "card"),
                                            setattr(s, "card", c),
                                            setattr(s, "card_shown", 0)))
            if narr:
                sub(0.35, narr)
            n = max(1, len(card["lines"]))
            for _ in range(n):
                push(dur * 0.45 / n, lambda s=st: setattr(s, "card_shown", s.card_shown + 1))
            push(max(1.5, dur - dur * 0.45), lambda: None)
            clear_sub(0.0)
    if open_sub[0] is not None:
        subs.append([open_sub[1], t, open_sub[0]])
    return events, t, st, subs



def apply_shift(events, subs, total, ndur):
    cuts = []
    for s, e, text in subs:
        d = ndur.get(text, 0.0)
        need = max(0.0, d + 0.32 - (e - s))
        if need > 0.01:
            cuts.append((e, need))

    def shift(x):
        return sum(v for c, v in cuts if x >= c)

    new_events = [(t + shift(t), fn) for t, fn in events]
    new_subs = [(s + shift(s), e + shift(e), text) for s, e, text in subs]
    return new_events, new_subs, total + sum(v for _, v in cuts)


# ---------------- 绘制 ----------------
_base = None


def base_frame():
    """桌面底图 + 窗口阴影 + 标题栏里不随标签变化的固定部分，只画一次。"""
    global _base
    if _base is not None:
        return _base
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        k = y / (H - 1)
        d.line([0, y, W, y], fill=tuple(int(a + (b - a) * k) for a, b in zip(DESK_TOP, DESK_BOT)))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle(
        [WIN_X + 4, WIN_Y + 10, WIN_X + WIN_W - 4, WIN_Y + WIN_H + 10], 12, fill=(0, 0, 0, 170))
    img = Image.alpha_composite(img.convert("RGBA"), sh.filter(ImageFilter.GaussianBlur(14)))
    img = img.convert("RGB")
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([WIN_X, WIN_Y, WIN_X + WIN_W, WIN_Y + WIN_H], 8, fill=WIN)
    d.rounded_rectangle([WIN_X, WIN_Y, WIN_X + WIN_W, WIN_Y + 16], 8, fill=TITLEBAR)
    d.rectangle([WIN_X, WIN_Y + 8, WIN_X + WIN_W, TAB_BOT], fill=TITLEBAR)
    # 管理员盾牌
    cx, cy = WIN_X + 21, WIN_Y + TITLE_H // 2
    d.polygon([(cx - 9, cy - 9), (cx + 9, cy - 9), (cx + 9, cy + 1), (cx, cy + 10),
               (cx - 9, cy + 1)], outline=(150, 150, 150))
    # 窗口按钮
    by = WIN_Y + TITLE_H // 2
    for off, glyph in ((31, "close"), (88, "max"), (145, "min")):
        gx = WIN_X + WIN_W - off
        if glyph == "min":
            d.line([gx - 5, by, gx + 5, by], fill=CHROME_FG)
        elif glyph == "max":
            d.rectangle([gx - 5, by - 5, gx + 5, by + 5], outline=CHROME_FG)
        else:
            d.line([gx - 5, by - 5, gx + 5, by + 5], fill=CHROME_FG)
            d.line([gx + 5, by - 5, gx - 5, by + 5], fill=CHROME_FG)
    _base = img
    return _base


def mixed_len(s, mono=MONO, cjk=CJK_S):
    return sum((cjk if _is_cjk(ch) else mono).getlength(ch) for ch in s)


def draw_chrome(d, st):
    title = st.tab_title
    while mixed_len(title, UI, UI_CJK) > 250:
        title = title[:-1]
    if title != st.tab_title:
        title += "…"
    tw = mixed_len(title, UI, UI_CJK)
    tab_r = TAB_X + 11 + 18 + 14 + tw + 16 + 10 + 14
    d.rounded_rectangle([TAB_X, TAB_TOP, tab_r, TAB_BOT + 6], 8, fill=WIN)
    d.rectangle([TAB_X, TAB_BOT - 8, tab_r, TAB_BOT + 1], fill=WIN)
    cy = (TAB_TOP + TAB_BOT) // 2
    ix, iy = TAB_X + 11, cy - 7
    d.rounded_rectangle([ix, iy, ix + 18, iy + 14], 2, fill=(30, 30, 30), outline=(170, 170, 170))
    d.text((ix + 2, iy + 1), "C:\\_", font=ICON, fill=(210, 210, 210))
    draw_mixed(d, ix + 32, cy - 10, title, (255, 255, 255), UI, UI_CJK)
    cx = tab_r - 24
    d.line([cx, cy - 5, cx + 10, cy + 5], fill=CHROME_FG)
    d.line([cx + 10, cy - 5, cx, cy + 5], fill=CHROME_FG)
    px = tab_r + 20
    d.line([px, cy, px + 12, cy], fill=CHROME_FG)
    d.line([px + 6, cy - 6, px + 6, cy + 6], fill=CHROME_FG)
    d.line([tab_r + 46, WIN_Y + 12, tab_r + 46, TAB_BOT - 12], fill=DIVIDER)
    vx = tab_r + 58
    d.line([vx, cy - 2, vx + 5, cy + 3, vx + 10, cy - 2], fill=CHROME_FG)


def draw_prompt(d, x, y, shell, cont, st):
    if shell == "ps":
        return draw_mixed(d, x, y, CMD_PROMPT + " ", FG)
    if cont:
        return draw_mixed(d, x, y, "> ", FG)
    x = draw_mixed(d, x, y, BASH_USER, GREEN)
    x = draw_mixed(d, x, y, ":", FG)
    x = draw_mixed(d, x, y, st.path, BLUE)
    return draw_mixed(d, x, y, "$ ", FG)


def draw_out(d, x, y, s, noterm):
    pre, rest = split_prefix(s)
    if not pre or noterm:
        return draw_mixed(d, x, y, s, FG)
    col = PWN_PREFIX[pre]
    if pre == "[ERROR]":
        w = MONO.getlength(pre)
        d.rectangle([x, y + 2, x + w + 1, y + LINE_H - 3], fill=col)
        d.text((x, y), pre, font=MONO, fill=FG)
        x += w
    else:
        x = draw_mixed(d, x, y, pre, col)
    draw_mixed(d, x, y, " " + rest, FG)


def draw_terminal(d, st):
    draw_chrome(d, st)
    lines = st.scroll[-MAX_LINES:]
    y = TEXT_TOP
    for kind, s, shell in lines:
        cont = kind in ("input_cont", "cmd_cont")
        if kind in ("input", "input_cont"):
            x = draw_prompt(d, TEXT_LEFT, y, shell, cont, st)
            x = draw_mixed(d, x, y, s, FG)
            if int(_now * 2.2) % 2 == 0:
                d.rectangle([x + 1, y + 2, x + 2, y + LINE_H - 3], fill=CUR)
        elif kind in ("cmd", "cmd_cont"):
            x = draw_prompt(d, TEXT_LEFT, y, shell, cont, st)
            draw_mixed(d, x, y, s, FG)
        else:
            draw_out(d, TEXT_LEFT, y, s, st.noterm)
        y += LINE_H
    n = len(st.scroll)
    if n > MAX_LINES:
        track = TEXT_BOTTOM - TEXT_TOP
        th = max(24, int(track * MAX_LINES / n))
        ty = TEXT_TOP + int((track - th) * (n - MAX_LINES) / n)
        d.rounded_rectangle([WIN_X + WIN_W - 9, ty, WIN_X + WIN_W - 6, ty + th], 2,
                            fill=(110, 110, 110))


def centered(d, y, text, font, fill):
    d.text((W / 2 - font.getlength(text) / 2, y), text, font=font, fill=fill)
    return y


def draw_card(d, st):
    card = st.card
    accent = card.get("accent", ACCENT)
    d.rectangle([0, 0, W, H], fill=BG)
    d.rectangle([0, 0, W, 6], fill=accent)
    title = card["title"]
    centered_text = title in ("《软件与系统安全》实验 2A", "中级选做：ret2csu64",
                              "附：ret2shellcode（未通过）", "谢谢", "结果汇总")
    if centered_text:
        y = 220 if title == "《软件与系统安全》实验 2A" else 150
        centered(d, y, title, CJK_XL if title == "《软件与系统安全》实验 2A" else CJK_L, WHITE)
        y += 110 if title == "《软件与系统安全》实验 2A" else 78
        if card.get("sub"):
            for part in wrap_line(card["sub"], W - 320, CJK, CJK):
                centered(d, y, part, CJK, (170, 180, 195))
                y += 42
        y += 26
        if title == "《软件与系统安全》实验 2A":
            d.line([W / 2 - 260, y, W / 2 + 260, y], fill=(60, 66, 78))
            y += 34
            shown = st.card_shown
            for i, line in enumerate(card["lines"][:shown]):
                f = CJK_M if i == 0 else CJK
                centered(d, y, line, f, WHITE if i == 0 else (185, 195, 210))
                y += 56 if i == 0 else 40
        elif title == "结果汇总":
            draw_summary_table(d, y - 10)
            shown = st.card_shown
            for line in card["lines"][:shown]:
                d.text((96, y + 300), line, font=CJK_S, fill=FG)
        else:
            shown = st.card_shown
            for line in card["lines"][:shown]:
                for part in wrap_line(line, W - 240, CJK_S, CJK_S):
                    centered(d, y, part, CJK_S, (200, 208, 220))
                    y += 34
    else:
        y = 96
        d.text((92, y), title, font=CJK_L, fill=WHITE)
        y += 74
        if card.get("sub"):
            for part in wrap_line(card["sub"], W - 200, CJK, CJK):
                d.text((94, y), part, font=CJK, fill=(170, 180, 195))
                y += 40
        y += 20
        if card["title"].startswith("32 位"):
            draw_stack_diagram(d, y, accent)
            y += 190
        shown = st.card_shown
        for line in card["lines"][:shown]:
            for part in wrap_line(line, W - 200, CJK_S, CJK_S):
                d.text((96, y), part, font=CJK_S, fill=(200, 208, 220))
                y += 34
    if card.get("footer"):
        f = CJK_S
        d.text((W / 2 - f.getlength(card["footer"]) / 2, H - 150), card["footer"],
               font=f, fill=DIM)


def draw_stack_diagram(d, y, accent):
    boxes = [("填充 24B", 300), ("saved ebp", 210), ("函数地址", 200),
             ("返回地址槽", 210), ("参数 1", 150), ("参数 2", 150)]
    x = 92
    for name, w in boxes:
        d.rounded_rectangle([x, y, x + w, y + 62], 6, fill=(28, 32, 38), outline=accent)
        d.text((x + w / 2 - CJK_S.getlength(name) / 2, y + 17), name, font=CJK_S, fill=WHITE)
        x += w
    d.text((92, y + 70), "gets / read 的溢出方向 ───────────────────────────────────────→",
           font=CJK_S, fill=DIM)
    d.text((92, y + 102), "低地址", font=CJK_S, fill=DIM)
    hi = "高地址"
    d.text((x - CJK_S.getlength(hi), y + 102), hi, font=CJK_S, fill=DIM)


def draw_summary_table(d, y):
    x0, x1, x2 = 96, 470, 1300
    d.text((x0, y), "题目", font=CJK_S, fill=CYAN)
    d.text((x1, y), "技术要点", font=CJK_S, fill=CYAN)
    d.text((x2, y), "结果", font=CJK_S, fill=CYAN)
    y += 32
    d.line([x0, y - 8, W - 92, y - 8], fill=(70, 76, 86))
    for name, tech, res in SUMMARY_ROWS:
        d.text((x0, y), name, font=CJK_S, fill=FG)
        d.text((x1, y), tech, font=CJK_S, fill=(175, 185, 200))
        d.text((x2, y), "OK  拿到 shell" if res == "PASS" else "NG  未通过",
               font=CJK_S, fill=GREEN if res == "PASS" else RED)
        y += 35


def draw_subtitle(d, st):
    if not st.sub:
        return
    parts = wrap_line(st.sub, W - 240, CJK, CJK)
    bh = 22 + 38 * len(parts)
    y0 = H - 12 - bh
    d.rounded_rectangle([70, y0, W - 70, y0 + bh], 8, fill=(0, 0, 0))
    yy = y0 + 12
    for p in parts:
        d.text((W / 2 - CJK.getlength(p) / 2, yy), p, font=CJK, fill=WHITE)
        yy += 38


def draw_frame(st):
    if st.mode == "card":
        img = Image.new("RGB", (W, H), BG)
    else:
        img = base_frame().copy()
    d = ImageDraw.Draw(img)
    d.text((WIN_X, 10), "实验 2A · 基于栈溢出的 ROP 利用", font=CJK_S, fill=(110, 118, 130))
    if st.mode == "card":
        draw_card(d, st)
    else:
        draw_terminal(d, st)
        if st.scene_label:
            label = SECTION_TITLES.get(st.scene_label, st.scene_label)
            d.text((WIN_X + WIN_W - CJK_S.getlength(label), 10), label, font=CJK_S,
                   fill=(130, 130, 140))
    draw_subtitle(d, st)
    return img


# ---------------- 配音 ----------------
def collect_texts(cap):
    texts = []
    for scene in SCENES:
        if scene[0] in ("term", "ssh"):
            texts.extend(scene[3] or [])
        else:
            n = CARD_NARR.get(scene[0])
            if n:
                texts.append(n)
    return list(dict.fromkeys(texts))


def build_narration(subs, total, out_wav):
    sr = narration.SR
    total_samples = int((total + 1.2) * sr)
    track = np.zeros(total_samples, dtype=np.float32)
    for s, e, text in subs:
        if not text:
            continue
        p = narration.synth(text)
        data, fr = narration.read_wav(p)
        a = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
        start = int((s + 0.12) * sr)
        end = start + len(a)
        if end > len(track):
            track = np.pad(track, (0, end - len(track)))
        track[start:end] += a
    peak = float(np.max(np.abs(track))) or 1.0
    track = np.clip(track / peak * 0.92, -1.0, 1.0)
    pcm = (track * 32767).astype(np.int16)
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return out_wav


def main():
    global _now
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "ex2a_play.mp4"))
    ap.add_argument("--capture", default=os.path.join(HERE, "capture.json"))
    ap.add_argument("--preview", default="")
    ap.add_argument("--silent", action="store_true")
    ap.add_argument("--no-voice", action="store_true", help="不合成配音（离线预览用）")
    args = ap.parse_args()

    cap = json.load(open(args.capture, encoding="utf-8"))

    ndur = {}
    if not args.no_voice:
        print("[i] 合成配音 ...")
        for t in collect_texts(cap):
            ndur[t] = narration.duration(narration.synth(t))
        print(f"[i] 配音 {len(ndur)} 条，合计 {sum(ndur.values()):.1f}s")
    else:
        print("[i] --no-voice：跳过配音，时长按纯画面节奏")

    events, total, st, subs = build_events(cap, ndur)
    events, subs, total = apply_shift(events, subs, total, ndur)
    n_frames = int(total * FPS)
    print(f"[i] duration={total:.1f}s frames={n_frames} subs={len(subs)}")

    if args.preview:
        want = sorted(float(x) for x in args.preview.split(","))
        ei = 0
        for i in range(n_frames):
            _now = i / FPS
            while ei < len(events) and events[ei][0] <= _now:
                events[ei][1]()
                ei += 1
            if want and _now >= want[0]:
                p = os.path.join(HERE, f"preview_{want[0]:.0f}.png")
                draw_frame(st).save(p)
                print("[i] saved", p)
                want.pop(0)
                if not want:
                    return
        return

    silent = os.path.join(HERE, "_video_silent.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-pix_fmt", "yuv420p", silent]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    ei = 0
    for i in range(n_frames):
        _now = i / FPS
        while ei < len(events) and events[ei][0] <= _now:
            events[ei][1]()
            ei += 1
        proc.stdin.write(draw_frame(st).tobytes())
        if i % 1000 == 0:
            print(f"[i] frame {i}/{n_frames}")
    proc.stdin.close()
    proc.wait()

    if args.silent or args.no_voice:
        os.replace(silent, args.out)
        print("[+] wrote", args.out)
        return

    wav = os.path.join(HERE, "_narration.wav")
    build_narration(subs, total, wav)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav,
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
                    "-shortest", "-movflags", "+faststart", args.out], check=True)
    os.remove(silent)
    print("[+] wrote", args.out, os.path.getsize(args.out) // 1024, "KiB")


_now = 0.0

if __name__ == "__main__":
    main()