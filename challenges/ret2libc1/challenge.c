#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

/*
 * 课件 ret2libc1 的要点：代码段里"藏着" system@plt 与 "/bin/sh" 字符串，
 * 但正常执行路径不会调用它们（hello 只被取地址，放进 volatile 指针防止
 * 被 gcc/链接器当作死代码剔除）。攻击者要靠溢出把控制流搬过去。
 */
static volatile void *keep = (void *)0;

__attribute__((used)) void hidden() {
    system("/bin/sh");
    exit(0);
}

void vulnerable() {
    char buf[8];
    read(STDIN_FILENO, buf, 0x100);
}

int main(int argc, char **argv) {
    keep = (void *)hidden;
    puts("ret2libc1: hidden code exists but is never called");
    vulnerable();
    return 0;
}
