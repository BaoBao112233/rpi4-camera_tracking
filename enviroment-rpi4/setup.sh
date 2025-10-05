sudo apt install -y qemu-user qemu-user-static binfmt-support
docker buildx build --platform linux/arm64 -t test-rpi:latest --load .
docker run -it --rm --platform linux/arm64 test-rpi:latest
