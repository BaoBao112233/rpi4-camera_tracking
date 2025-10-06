# Cải Tiến Camera Tracking - Fix Detection & H264 Issues

## 🔧 Các Cải Tiến Đã Thực Hiện

### 1. Cải Thiện Detection (Phát hiện được nhiều người hơn)

**Vấn đề gốc:** Chỉ detect được 2 người thay vì 3 người như trong ảnh

**Giải pháp:**
- ✅ **Giảm Confidence Threshold:** Từ 0.5 xuống 0.3 để nhạy hơn
- ✅ **Thêm Non-Maximum Suppression (NMS):** Loại bỏ các detection trùng lặp
- ✅ **Cải thiện xử lý bounding box:** Kiểm tra tính hợp lệ trước khi thêm vào kết quả
- ✅ **Tối ưu hóa model inference:** Xử lý outputs của EfficientDet tốt hơn

### 2. Giảm Lỗi H264 Decoder

**Vấn đề gốc:** 
```
[h264 @ 0x39212ba0] left block unavailable for requested intra mode
[h264 @ 0x39212ba0] error while decoding MB 0 41, bytestream 244
```

**Giải pháp:**
- ✅ **Giảm Buffer Size:** Từ default xuống 1 để tránh buffer overflow
- ✅ **Giảm FPS:** Xuống 15 FPS để giảm tải decoder
- ✅ **Thêm Frame Skipping:** Skip một số frame để tránh overload
- ✅ **Robust Frame Reader:** Tự động khởi tạo lại camera khi gặp lỗi
- ✅ **Cải thiện Error Handling:** Xử lý lỗi decoder tốt hơn

## 📁 Các File Đã Được Cập Nhật

### `main.py`
- Thêm hàm `apply_nms()` để loại bỏ detection trùng lặp
- Cập nhật `count_people_in_frame()` với NMS và confidence threshold 0.3
- Cải thiện validation bounding box

### `web_server.py`
- Cập nhật `CameraStream` class sử dụng `RobustFrameReader`
- Thêm frame skipping và error recovery
- Cải thiện `generate_frames()` với frame rate control
- Thêm API để điều chỉnh detection parameters

### `camera_config.py` (Mới)
- Class `RobustFrameReader` với error handling mạnh mẽ
- Hàm `setup_camera_optimal()` với cấu hình tối ưu
- Auto-recovery khi camera gặp lỗi

### `config.optimized.json` (Mới)
- Cấu hình tối ưu cho detection và camera
- Tham số performance tuning

### `test_improvements.py` (Mới)
- Script test toàn diện để kiểm tra cải tiến
- Test performance và stability

## 🚀 Cách Chạy Test

### 1. Test Cơ Bản
```bash
cd /home/baobao/Projects/rpi4-camera_tracking
python test_improvements.py
```

### 2. Chạy Main Program (Cải Tiến)
```bash
python main.py
# Chọn option 1 cho real-time detection
```

### 3. Chạy Web Server (Cải Tiến)
```bash
python web_server.py
# Truy cập http://localhost:8000
```

## ⚙️ Tham Số Tối Ưu Mới

### Detection Parameters
- **Confidence Threshold:** 0.3 (giảm từ 0.5)
- **NMS Threshold:** 0.5
- **Max Detections:** 10

### Camera Parameters
- **Buffer Size:** 1 (giảm từ default)
- **FPS:** 15 (giảm từ 30)
- **Resolution:** 640x480
- **FOURCC:** MJPG
- **Exposure:** -6 (tăng tốc độ)

### Performance Parameters
- **Process Every N Frames:** 2
- **JPEG Quality:** 70
- **Stream FPS:** 15
- **Max Frame Skip:** 1

## 🔍 API Mới

### Điều Chỉnh Detection
```bash
curl -X POST "http://localhost:8000/api/detection/config" \
  -H "Content-Type: application/json" \
  -d '{
    "confidence_threshold": 0.3,
    "nms_threshold": 0.5
  }'
```

### Live Detection với Confidence Thấp
```bash
curl "http://localhost:8000/api/detection/live"
```

## 📊 Kết Quả Mong Đợi

### Trước Cải Tiến
- ❌ Chỉ detect 2/3 người
- ❌ Nhiều lỗi H264 decoder
- ❌ Frame drops thường xuyên
- ❌ Performance không ổn định

### Sau Cải Tiến
- ✅ Detect được 3/3 người (hoặc nhiều hơn)
- ✅ Giảm đáng kể lỗi H264
- ✅ Ít frame drops hơn
- ✅ Performance ổn định
- ✅ Auto-recovery khi gặp lỗi

## 🛠️ Debugging

### Kiểm Tra Lỗi H264
```bash
# Monitor logs khi chạy
tail -f /var/log/syslog | grep h264
```

### Test Detection Accuracy
```bash
# Chạy với debug mode
PYTHONPATH=/home/baobao/Projects/rpi4-camera_tracking python -c "
from main import count_people_in_frame
import cv2
frame = cv2.imread('test_image.jpg')
people_count, detections = count_people_in_frame(frame, confidence_threshold=0.3)
print(f'Detected: {people_count} people')
for i, d in enumerate(detections):
    print(f'Person {i+1}: confidence={d[\"confidence\"]:.3f}')
"
```

### Kiểm Tra Camera Settings
```bash
# Liệt kê cameras available
ls /dev/video*

# Test camera cơ bản
ffplay /dev/video0

# Test RTSP stream
ffplay rtsp://your_camera_ip:554/stream
```

## 📈 Monitoring Performance

### Real-time Stats
- Truy cập: http://localhost:8000/api/stats
- Monitor FPS, confidence scores, uptime

### Logs
- Web server logs: Console output
- Detection accuracy: API responses
- Camera errors: System logs

## 🔧 Fine-tuning

### Để Tăng Sensitivity (Detect nhiều người hơn)
- Giảm `confidence_threshold` xuống 0.2-0.25
- Tăng `max_detections` lên 15-20

### Để Giảm False Positives
- Tăng `confidence_threshold` lên 0.4-0.5
- Giảm `nms_threshold` xuống 0.3-0.4

### Để Cải Thiện Performance
- Tăng `process_every_n_frames` lên 3-4
- Giảm `jpeg_quality` xuống 60
- Tăng `max_frame_skip` lên 2-3

## ⚠️ Lưu Ý Quan Trọng

1. **Camera Compatibility:** Một số camera có thể không hỗ trợ tất cả settings
2. **Hardware Resources:** RPi4 có thể cần cooling tốt khi chạy intensive
3. **Network Bandwidth:** RTSP streams cần bandwidth đủ và ổn định
4. **Model Accuracy:** EfficientDet có thể có accuracy khác nhau với lighting conditions

## 🆘 Troubleshooting

### Camera Không Mở Được
1. Kiểm tra `/dev/video*` devices
2. Test với `ffplay` hoặc `v4l2-ctl`
3. Reboot hoặc unplug/replug camera

### Detection Không Chính Xác
1. Kiểm tra lighting conditions
2. Thử điều chỉnh confidence threshold
3. Test với ảnh tĩnh trước

### Performance Kém
1. Kiểm tra CPU/Memory usage
2. Giảm resolution hoặc FPS
3. Tăng frame skipping

### H264 Errors Vẫn Xảy Ra
1. Thử codec khác (MJPG)
2. Giảm bitrate của RTSP stream
3. Kiểm tra network stability