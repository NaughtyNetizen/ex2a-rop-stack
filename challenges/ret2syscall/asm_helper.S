/*
 * ret2syscall 靶机需要二进制里存在 int $0x80。
 * 现代 glibc 的 syscall 走 vDSO，代码段里不再内联 0xcd 80，
 * 这里复刻赛题常见的"额外代码段"写法：一段钉住 syscall 入口的汇编，
 * 配合 ROPgadget 扫出的 popad / pop ecx / pop ebx 串成 execve 系统调用。
 * 注意 .S 由 gcc 先过 cpp 再进 as，所以这里直接写裸汇编。
 */
    .text
    .globl syscall_stub
    .type syscall_stub, @function
syscall_stub:
    push %ebp
    mov  %esp, %ebp
    popa
    nop
    nop
    int  $0x80
    leave
    ret
    .size syscall_stub, .-syscall_stub

    .globl keep_syscall_stub
    .type keep_syscall_stub, @function
keep_syscall_stub:
    push %ebp
    mov  %esp, %ebp
    call syscall_stub
    pop  %ebp
    ret
    .size keep_syscall_stub, .-keep_syscall_stub
