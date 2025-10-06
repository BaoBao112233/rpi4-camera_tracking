#!/bin/bash

echo "🚀 SETUP CẢI TIẾN CAMERA TRACKING"
echo "=================================="

# Kiểm tra Python version
python_version=$(python3 --version 2>&1)
echo "📍 Python version: $python_version"

# Kiểm tra pip
if ! command -v pip3 &> /dev/null; then
    echo "❌ pip3 không được cài đặt"
    echo "Cài đặt pip3..."
    sudo apt update
    sudo apt install python3-pip -y
fi

# Cài đặt system dependencies
echo "📦 Cài đặt system dependencies..."
sudo apt update
sudo apt install -y \
    python3-opencv \
    libopencv-dev \
    v4l-utils \
    ffmpeg \
    python3-dev \
    libhdf5-dev \
    libhdf5-serial-dev \
    libatlas-base-dev \
    libjasper-dev \
    libqtgui4 \
    libqt4-test

# Cài đặt Python packages
echo "🐍 Cài đặt Python packages..."

# Từ requirements.txt nếu có
if [ -f "requirements.txt" ]; then
    echo "📋 Cài đặt từ requirements.txt..."
    pip3 install -r requirements.txt
fi

# Cài đặt thêm packages cần thiết cho cải tiến
echo "🔧 Cài đặt packages cải tiến..."
pip3 install \
    opencv-python \
    numpy \
    tensorflow \
    pillow \
    fastapi \
    uvicorn \
    paho-mqtt

# Kiểm tra camera
echo "📷 Kiểm tra camera..."
if ls /dev/video* 1> /dev/null 2>&1; then
    echo "✅ Tìm thấy camera devices:"
    ls -la /dev/video*
else
    echo "⚠️  Không tìm thấy camera devices"
fi

# Test import các modules chính
echo "🧪 Test import modules..."
python3 -c "
try:
    import cv2
    print('✅ OpenCV import thành công')
    print(f'   Version: {cv2.__version__}')
except ImportError as e:
    print(f'❌ OpenCV import lỗi: {e}')

try:
    import numpy as np
    print('✅ NumPy import thành công')
    print(f'   Version: {np.__version__}')
except ImportError as e:
    print(f'❌ NumPy import lỗi: {e}')

try:
    import tensorflow as tf
    print('✅ TensorFlow import thành công')
    print(f'   Version: {tf.__version__}')
except ImportError as e:
    print(f'❌ TensorFlow import lỗi: {e}')

try:
    import fastapi
    print('✅ FastAPI import thành công')
except ImportError as e:
    print(f'❌ FastAPI import lỗi: {e}')

try:
    import paho.mqtt.client as mqtt
    print('✅ MQTT client import thành công')
except ImportError as e:
    print(f'❌ MQTT client import lỗi: {e}')
"

# Kiểm tra model files
echo "🤖 Kiểm tra model files..."
if [ -f "models/efficientdet_lite0.tflite" ]; then
    echo "✅ Model file tồn tại: efficientdet_lite0.tflite"
    ls -lh models/efficientdet_lite0.tflite
else
    echo "⚠️  Model file không tồn tại: efficientdet_lite0.tflite"
    echo "   Vui lòng đảm bảo model file được đặt trong thư mục models/"
fi

# Tạo config file nếu chưa có
if [ ! -f "config.json" ]; then
    echo "📝 Tạo config file từ template..."
    if [ -f "config.optimized.json" ]; then
        cp config.optimized.json config.json
        echo "✅ Đã tạo config.json từ config.optimized.json"
    elif [ -f "config.example.json" ]; then
        cp config.example.json config.json
        echo "✅ Đã tạo config.json từ config.example.json"
    fi
fi

echo ""
echo "🎉 SETUP HOÀN THÀNH!"
echo "==================="
echo ""
echo "📚 Các bước tiếp theo:"
echo "1. Kiểm tra camera: python3 test_improvements.py"
echo "2. Chạy detection: python3 main.py"
echo "3. Chạy web server: python3 web_server.py"
echo ""
echo "📖 Đọc README_IMPROVEMENTS.md để biết thêm chi tiết"
echo ""
echo "🐛 Nếu gặp vấn đề:"
echo "   - Kiểm tra camera connection"
echo "   - Đảm bảo model files tồn tại"
echo "   - Xem logs để debug"
echo ""