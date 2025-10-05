# People Counter Web API

## Mô tả
Hệ thống đếm người real-time với web interface và REST API sử dụng FastAPI, OpenCV và TensorFlow.

## Tính năng

### 🎥 Web Interface
- Hiển thị camera stream real-time
- Dashboard thống kê số người
- Lịch sử phát hiện
- Điều khiển camera (start/stop)

### 🔌 REST API
- **GET /api/people/current** - Số người hiện tại
- **GET /api/people/history** - Lịch sử phát hiện
- **GET /api/stats** - Thống kê tổng quan
- **POST /api/camera/start** - Bắt đầu camera
- **POST /api/camera/stop** - Dừng camera
- **GET /api/detection/live** - Detection real-time

## Cài đặt

### Requirements đã cài:
```bash
pip install fastapi uvicorn python-multipart opencv-python tensorflow pillow numpy
```

## Chạy Server

### 1. Chạy Web Server:
```bash
python web_server.py
```

### 2. Hoặc chạy với uvicorn:
```bash
uvicorn web_server:app --host 0.0.0.0 --port 8000 --reload
```

## Truy cập

- **Web Interface**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs
- **Video Stream**: http://localhost:8000/video_feed

## API Examples

### Lấy số người hiện tại:
```bash
curl http://localhost:8000/api/people/current
```

Response:
```json
{
  "people_count": 2,
  "timestamp": "2025-10-05T14:30:00",
  "camera_active": true
}
```

### Lấy thống kê:
```bash
curl http://localhost:8000/api/stats
```

Response:
```json
{
  "current_people_count": 2,
  "total_detections": 156,
  "average_confidence": 0.847,
  "max_people_recent": 3,
  ### 🎥 Web Interface
  - Hiển thị camera stream real-time
  - Dashboard thống kê số người hiện tại
  - Điều khiển camera (start/stop)

### Bắt đầu camera:
  - **MQTT Publish** - Tự động đẩy dữ liệu theo topic cấu hình

  ### 📡 MQTT Streaming
  - Payload JSON: `{"IP rpi4", "IP camera", "n_person", "time"}`
  - Chủ đề mặc định: `rpi4/people_counter`
  - Có thể cấu hình thông qua biến môi trường hoặc `config.json`
curl -X POST http://localhost:8000/api/camera/stop
```

  ### Requirements đã cài:
  ```bash
  pip install -r requirements.txt

### JavaScript (Fetch API):
```javascript
// Lấy số người hiện tại
async function getCurrentPeople() {
    const response = await fetch('/api/people/current');
    const data = await response.json();
    console.log(`Số người: ${data.people_count}`);
}

// Lấy thống kê
async function getStats() {
    const response = await fetch('/api/stats');
    const data = await response.json();
    "camera_active": true,
    "camera_ip": "192.168.1.200",
    "rpi_ip": "192.168.1.50"
}
```

### Python Client:
```python
import requests

# Lấy số người hiện tại
response = requests.get('http://localhost:8000/api/people/current')
data = response.json()
print(f"Số người: {data['people_count']}")

history = requests.get('http://localhost:8000/api/people/history?limit=10')
print(history.json())
```
    "system_uptime": "2025-10-05T14:30:00",
    "rpi_ip": "192.168.1.50",
    "camera_ip": "192.168.1.200",
    "mqtt_topic": "rpi4/people_counter",
    "uptime_seconds": 1234.56
## Cấu trúc Project

```
  # Lấy thống kê
  stats = requests.get('http://localhost:8000/api/stats')
  print(stats.json())

  # Lấy detection real-time
  live = requests.get('http://localhost:8000/api/detection/live')
  print(live.json())

  ```

  ## Cấu hình camera & MQTT

  Tạo file `config.json` (tuỳ chọn) hoặc sử dụng biến môi trường để cấu hình:

  ```json
  {
    "camera_rtsp_url": "rtsp://user:pass@192.168.1.200:554/stream",
    "camera_device_index": 0,
    "camera_ip": "192.168.1.200",
    "mqtt_host": "192.168.1.10",
    "mqtt_port": 1883,
    "mqtt_topic": "rpi4/people_counter",
    "mqtt_username": "user",
    "mqtt_password": "pass"
  }
  ```

  Các biến môi trường tương ứng (ưu tiên hơn file config):

  ```
  CAMERA_RTSP_URL, CAMERA_DEVICE_INDEX, CAMERA_IP
  MQTT_HOST, MQTT_PORT, MQTT_TOPIC, MQTT_USERNAME, MQTT_PASSWORD, MQTT_ENABLED, MQTT_PUBLISH_INTERVAL
  ```

  ### Lưu ý camera
  - Nếu cấu hình `CAMERA_RTSP_URL`, hệ thống sẽ ưu tiên RTSP (camera ethernet).
  - Nếu không mở được RTSP, hệ thống sẽ tự động fallback về camera cục bộ (`CAMERA_DEVICE_INDEX`, mặc định 0).

  ### Lưu ý MQTT
  - Payload gồm: `{"IP rpi4", "IP camera", "n_person", "time"}`.
  - Dữ liệu được publish với QoS=1 để đảm bảo độ tin cậy.
  - Có thể vô hiệu hóa MQTT bằng `MQTT_ENABLED=false`.
├── models/             # TensorFlow Lite models
│   ├── efficientdet_lite0.tflite
│   └── efficientdet_lite0_edgetpu.tflite
├── requirements.txt    # Python dependencies
└── README_API.md      # This file
```
  - Thử thay đổi camera index (0 → 1)
  - Kiểm tra RTSP URL đúng định dạng `rtsp://user:pass@ip:port/path`

  ### MQTT không nhận dữ liệu:
  - Kiểm tra broker và topic cấu hình đúng
  - Đảm bảo firewall không chặn port 1883
  - Xem log server để biết thông báo lỗi kết nối
### Camera không hoạt động:
- Kiểm tra camera có được kết nối không
- Thử thay đổi camera index (0 → 1)
- Kiểm tra quyền truy cập camera

### Model không load:
- Kiểm tra file model trong thư mục `models/`
- Đảm bảo TensorFlow được cài đúng phiên bản

### Performance issues:
- Giảm FPS trong `generate_frames()` (tăng `time.sleep`)
- Giảm resolution camera
- Sử dụng EdgeTPU model nếu có hardware

### MQTT test broker (new)
- Chạy `python mqtt_broker.py --host 0.0.0.0 --port 1883` để bật broker thử nghiệm.
- Khi cần bảo vệ, truyền kèm `--username` và `--password` (phải cung cấp cả hai).
- Mật khẩu được băm (sha-512) vào file tạm và tự động xóa khi broker tắt.
- Có thể dùng tool như `mqtt-cli` hoặc `mosquitto_sub` để subscribe topic `rpi4/people_counter`.

## Security Notes

⚠️ **Quan trọng**: Server này chạy trên `0.0.0.0:8000` - có thể truy cập từ mạng ngoài.

Trong production:
- Thêm authentication/authorization
- Sử dụng HTTPS
- Giới hạn rate limiting
- Chạy sau reverse proxy (nginx)
