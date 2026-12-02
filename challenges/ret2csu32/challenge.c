#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

extern void keep_csu_gadget(void);

void init() {
    setvbuf(stdout, NULL, _IONBF, 0);
    setvbuf(stdin, NULL, _IONBF, 0);
}

void vulnerable() {
    char buf[0x10];
    memset(buf, 0, sizeof(buf));
    read(STDIN_FILENO, buf, 0x100);
    puts(buf);
}

int main(int argc, char **argv, char **envp) {
    init();
    puts("What is your answer?");
    vulnerable();
    puts("Bye.");
    return 0;
}
