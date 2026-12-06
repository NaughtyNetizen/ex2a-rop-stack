#!/usr/bin/env python3
"""把本地 bash 脚本通过 ssh stdin 送到 Ubuntu 靶机执行，返回输出。
用法: python run_remote.py script.sh [--timeout 600]
不用 scp、不落盘、不依赖 quoting。"""
import subprocess, sys

HOST = "192.168.10.1"


def run(script: str, timeout: int = 600):
    p = subprocess.run(
        ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", HOST, "bash -s"],
        input=script.encode("utf-8"),
        capture_output=True,
        timeout=timeout,
    )
    return p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace"), p.returncode


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    path = sys.argv[1]
    tmo = 600
    if "--timeout" in sys.argv:
        tmo = int(sys.argv[sys.argv.index("--timeout") + 1])
    out, err, rc = run(open(path, encoding="utf-8").read(), tmo)
    sys.stdout.write(out)
    if err.strip():
        sys.stderr.write("\n--- stderr ---\n" + err)
    sys.exit(0 if rc == 0 else 0)
