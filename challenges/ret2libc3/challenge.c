#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

void vuln() {
    char buf[16];
    gets(buf);
}

void unused() {
    printf("unused, only to keep printf in the GOT\n");
}

int main() {
    setvbuf(stdout, NULL, _IONBF, 0); fflush(stdout);
    puts("Hello, ret2libc3\n");
    vuln();
    return 0;
}
