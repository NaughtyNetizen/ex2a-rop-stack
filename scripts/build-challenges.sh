#!/usr/bin/env bash
# 在容器内编译全部靶机：ret2* / ret2csu32 为 32 位，ret2csu64 为 64 位
set -uo pipefail
cd "$(dirname "$0")/.."

build() {
    local name="$1"; shift
    echo "==================== $name ===================="
    gcc "$@" -no-pie -fno-stack-protector -O0 \
        -Wno-stringop-overflow -Wno-unused-result -Wno-deprecated-declarations \
        -o "challenges/$name/$name" "challenges/$name/challenge.c" \
        || { echo "[!] $name BUILD FAILED"; return 1; }
    readelf -h "challenges/$name/$name" | grep -E "  (Class|Type|Machine):"
    nm -D "challenges/$name/$name" 2>/dev/null | grep -q "__stack_chk_fail" && echo "Canary: yes" || echo "Canary: no"
    readelf -lW "challenges/$name/$name" | grep -E "GNU_STACK|GNU_RELRO" || echo "no GNU_RELRO (Partial RELRO)"
}

for n in ret2text ret2libc1 ret2libc2 ret2libc3; do
    build "$n" -m32 || true
done
build ret2shellcode -m32 -Wl,-z,execstack || true
# 带 .S 的目标默认没有 GNU_STACK 注记（会退化成 RWE），显式钉成 noexecstack，
# 保证除 ret2shellcode 外所有靶机都保留 NX，和课件的"仅关闭 PIE 与 Canary"一致
build ret2syscall -m32 -Wl,-z,noexecstack challenges/ret2syscall/asm_helper.S || true
build ret2csu32 -m32 -Wl,-z,noexecstack challenges/ret2csu32/csu_legacy_i386.S || true
build ret2csu64 -Wl,-z,noexecstack || true

libc="$(gcc -m32 -print-file-name=libc.so.6)"
echo "[i] i386 libc -> $libc"
cp -f "$libc" challenges/ret2libc3/libc-i386.so.6
cp -f "$libc" challenges/ret2csu32/libc-i386.so.6 2>/dev/null || true
echo "[+] done"
