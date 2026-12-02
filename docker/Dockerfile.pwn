FROM ubuntu:20.04

ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

RUN sed -i 's@//archive.ubuntu.com@//mirrors.aliyun.com@g; s@//security.ubuntu.com@//mirrors.aliyun.com@g' /etc/apt/sources.list \
 && apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl wget git less file vim-tiny \
      gcc g++ gcc-multilib libc6-dev-i386 binutils \
      gdb python3 python3-pip python3-venv qemu-user-static \
 && rm -rf /var/lib/apt/lists/*

RUN python3 -m venv /opt/venv \
 && /opt/venv/bin/pip config set global.index-url https://mirrors.aliyun.com/pypi/simple \
 && /opt/venv/bin/pip install --no-cache-dir "pwntools>=4.14" ropgadget

ENV PATH="/opt/venv/bin:$PATH"
WORKDIR /work
CMD ["bash"]
