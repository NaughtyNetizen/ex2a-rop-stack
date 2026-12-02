#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

void vulnerable() {
    char buf[8];
    read(STDIN_FILENO, buf, 0x100);
}

int main(int argc, char **argv) {
    puts("ret2libc2: read@got will be resolved at startup");
    vulnerable();
    return 0;
}
