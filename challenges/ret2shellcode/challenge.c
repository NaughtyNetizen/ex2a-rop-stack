#include <stdio.h>
#include <stdlib.h>
#include <string.h>

char buf2[100];

void vulnerable() {
    char buf[10];
    memset(buf, 0, 10);
    fgets(buf, 64, stdin);
    strncpy(buf2, buf, 200);
    printf("buf2: %p\n", buf2);
    printf("buffer: %p\n", buf);
    fflush(stdout);
    if (strstr(buf, "sh") != NULL) {
        puts("no sh");
        exit(-1);
    }
    puts("buffer: buf2, do it.");
    fflush(stdout);
    fgets(buf, 64, stdin);
    if (strstr(buf, "sh") != NULL) {
        puts("no sh");
        exit(-1);
    }
    strncpy(buf2, buf, 200);
}

int main(int argc, char **argv) {
    setbuf(stdin, NULL);
    setbuf(stdout, NULL);
    vulnerable();
    return 0;
}
