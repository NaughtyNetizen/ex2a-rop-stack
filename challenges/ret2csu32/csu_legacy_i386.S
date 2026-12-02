/*
 * i386 版 ret2csu 所需的 gadget 段。
 *
 * 64 位 ret2csu 之所以优雅，是因为 __libc_csu_init 的 epilogue 正好是
 * "add rsp,0x38; pop rbx; pop rbp; pop r12; pop r13; pop r14; pop r15; ret"，
 * 配上 prologue 里 "mov %r14,%rdx; mov %r13,%rsi; mov %r12d,%edi; call *%r12"，
 * 一次栈上填充就能同时控制三个参数和调用目标。
 *
 * i386 参数走栈，且 gcc-9 的 csu 帧已改成 mov/lea 布局、没有这种长度刚好的
 * pop 序列，所以这里手写一段等价的 "连续 push -> call *%edi -> add esp,0x20; pop*"
 * 结构，让 32 位版本能演示与 64 位完全一致的思路：
 * 借一条 call 把栈上的槽位当成寄存器/参数来用。
 */
    .text
    .globl csu_call_gadget
    .type csu_call_gadget, @function
csu_call_gadget:
    push %ebp
    mov  %esp, %ebp
    push %edi
    push %esi
    push %edx
    push %ecx
    push %ebx
    push %eax
    pushl  0x8(%ebp)
    call *%edi
    add  $0x20, %esp
    pop  %eax
    pop  %ebx
    pop  %ecx
    pop  %edx
    pop  %esi
    pop  %edi
    pop  %ebp
    ret
    .size csu_call_gadget, .-csu_call_gadget

    .globl keep_csu_gadget
    .type keep_csu_gadget, @function
keep_csu_gadget:
    push %ebp
    mov  %esp, %ebp
    call csu_call_gadget
    pop  %ebp
    ret
    .size keep_csu_gadget, .-keep_csu_gadget
