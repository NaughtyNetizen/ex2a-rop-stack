#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern char *gets(char *s);

__attribute__((used)) void success() {
    puts("You Hava already controlled it.");
    system("/bin/sh");
    exit(0);
}

void vulnerable() {
    char s[12];
    gets(s);
    puts(s);
}

int main(int argc, char **argv) {
    vulnerable();
    return 0;
}
