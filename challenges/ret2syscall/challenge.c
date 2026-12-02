#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <string.h>

void vulnerable() {
    char dest[0x10];
    char src[12] = {0};
    strcpy(src, "test");
    read(STDIN_FILENO, dest, 0x64);
}

int main(int argc, char **argv) {
    setuid(0);
    vulnerable();
    return 0;
}

