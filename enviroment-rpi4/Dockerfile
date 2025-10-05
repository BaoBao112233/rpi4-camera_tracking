# Dockerfile
FROM --platform=linux/arm64 ubuntu:22.04

# Cài đặt các gói cần thiết
RUN apt-get update && apt-get install -y \
    wget \
    git \
    curl \
    build-essential \
    python3 \
    python3-pip \
    && rm -rf /var/lib/apt/lists/*

# Cài Miniforge (conda cho ARM64)
RUN wget https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-aarch64.sh -O /tmp/miniforge.sh \
    && bash /tmp/miniforge.sh -b -p /opt/conda \
    && rm /tmp/miniforge.sh

ENV PATH=/opt/conda/bin:$PATH

# Tạo môi trường conda giống Raspberry Pi 4 (ví dụ Python 3.9)
RUN conda create -n rpi-env python=3.9 -y

# Kích hoạt môi trường khi vào container
SHELL ["conda", "run", "-n", "rpi-env", "/bin/bash", "-c"]

WORKDIR /workspace
CMD ["/bin/bash"]
