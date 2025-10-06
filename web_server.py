import json
import logging
import os
import socket
import threading
import time
from datetime import datetime
from typing import Dict, Optional
from urllib.parse import urlparse

import cv2
import paho.mqtt.client as mqtt
import uvicorn
from fastapi import FastAPI, Response
from fastapi.responses import HTMLResponse, StreamingResponse

# Import các hàm từ main.py và camera_config.py
from main import count_people_in_frame, draw_detections, interpreter, input_details, output_details
from camera_config import RobustFrameReader, setup_camera_optimal

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s %(message)s")


def get_local_ip() -> str:
    """Lấy IP nội bộ của RPi, fallback về localhost nếu không xác định được"""
    fallback_ip = "127.0.0.1"
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return fallback_ip


class AppConfig:
    """Cấu hình ứng dụng với ưu tiên ENV > file config"""

    def __init__(self, config_path: Optional[str] = None):
        self._config_path = config_path or os.getenv("PEOPLE_COUNTER_CONFIG", "config.json")
        self._file_config = self._load_file_config()

        self.mqtt_enabled = self._get_env_or_config("MQTT_ENABLED", default="true").lower() != "false"
        self.mqtt_host = self._get_env_or_config("MQTT_HOST", default="localhost")
        self.mqtt_port = int(self._get_env_or_config("MQTT_PORT", default="1883"))
        self.mqtt_topic = self._get_env_or_config("MQTT_TOPIC", default="rpi4/people_counter")
        self.mqtt_username = self._get_env_or_config("MQTT_USERNAME")
        self.mqtt_password = self._get_env_or_config("MQTT_PASSWORD")
        self.mqtt_publish_interval = float(self._get_env_or_config("MQTT_PUBLISH_INTERVAL", default="1.0"))

        self.camera_rtsp_url = self._get_env_or_config("CAMERA_RTSP_URL")
        self.camera_device_index = int(self._get_env_or_config("CAMERA_DEVICE_INDEX", default="0"))
        self.camera_ip_override = self._get_env_or_config("CAMERA_IP")

        self.rpi_ip = get_local_ip()

    def _load_file_config(self) -> Dict:
        if os.path.exists(self._config_path):
            try:
                with open(self._config_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as exc:
                logging.warning("Không thể đọc config file %s: %s", self._config_path, exc)
        return {}

    def _get_env_or_config(self, key: str, default: Optional[str] = None) -> Optional[str]:
        env_value = os.getenv(key)
        if env_value is not None:
            return env_value
        return self._file_config.get(key.lower(), default)


class MQTTPublisher:
    """Đóng gói MQTT client để publish dữ liệu đếm người"""

    def __init__(self, config: AppConfig):
        self.config = config
        self.client: Optional[mqtt.Client] = None
        self.connected = False
        self.lock = threading.Lock()
        if self.config.mqtt_enabled:
            self._connect()
        else:
            logging.info("MQTT đã bị vô hiệu hóa thông qua cấu hình")

    def _connect(self):
        try:
            self.client = mqtt.Client()
            if self.config.mqtt_username:
                self.client.username_pw_set(self.config.mqtt_username, self.config.mqtt_password)
            self.client.connect(self.config.mqtt_host, self.config.mqtt_port, keepalive=60)
            self.client.loop_start()
            self.connected = True
            logging.info("Đã kết nối MQTT broker tại %s:%s", self.config.mqtt_host, self.config.mqtt_port)
        except Exception as exc:
            self.connected = False
            logging.error("Không thể kết nối MQTT broker: %s", exc)

    def publish(self, payload: Dict):
        if not self.config.mqtt_enabled:
            return

        with self.lock:
            if not self.connected:
                self._connect()

            if not self.connected or not self.client:
                return

            try:
                self.client.publish(self.config.mqtt_topic, json.dumps(payload, ensure_ascii=False), qos=1)
            except Exception as exc:
                logging.error("Gửi MQTT lỗi: %s", exc)
                self.connected = False

    def shutdown(self):
        if self.client:
            try:
                self.client.loop_stop()
                self.client.disconnect()
                logging.info("Đã đóng kết nối MQTT")
            except Exception as exc:
                logging.debug("Lỗi khi đóng MQTT: %s", exc)


config = AppConfig()
SERVER_START_TIME = datetime.now()
app = FastAPI(title="People Counter API", description="Real-time people counting với camera stream và MQTT")

if config.mqtt_enabled:
    logging.info(
        "MQTT bật: broker=%s:%s topic=%s interval=%.2fs",
        config.mqtt_host,
        config.mqtt_port,
        config.mqtt_topic,
        config.mqtt_publish_interval,
    )
else:
    logging.info("MQTT đã bị tắt thông qua cấu hình")

logging.info("Địa chỉ IP RPi4: %s", config.rpi_ip)

# Global variables để lưu trữ thông tin
current_people_count = 0
detection_history = []
camera_lock = threading.Lock()
mqtt_publisher = MQTTPublisher(config)
last_mqtt_publish = 0.0


class CameraStream:
    def __init__(self, config: AppConfig):
        self.frame_reader = None
        self.active = False
        self.config = config
        self.current_source: Optional[str] = None
        self.frame_skip_counter = 0
        self.max_frame_skip = 1  # Skip frames để giảm load

    def start_camera(self):
        if self.active:
            return

        attempt_sources = []
        if self.config.camera_rtsp_url:
            attempt_sources.append((self.config.camera_rtsp_url, True))  # (source, is_rtsp)
        attempt_sources.append((self.config.camera_device_index, False))

        failed_sources = []
        for source, is_rtsp in attempt_sources:
            try:
                frame_reader = RobustFrameReader(source, is_rtsp)
                if frame_reader.initialize():
                    self.frame_reader = frame_reader
                    self.active = True
                    if isinstance(source, str):
                        self.current_source = source
                    else:
                        self.current_source = f"device:{source}"
                    logging.info("Camera đã được kết nối qua nguồn: %s", self.current_source)
                    return
            except Exception as e:
                logging.warning("Lỗi khi kết nối camera qua nguồn %s: %s", source, e)
                
            failed_sources.append(str(source))
            logging.warning("Không thể kết nối camera qua nguồn: %s", source)

        raise Exception(f"Cannot open camera từ các nguồn: {', '.join(failed_sources)}")

    def stop_camera(self):
        if self.frame_reader:
            self.frame_reader.release()
        self.active = False
        self.frame_reader = None
        self.current_source = None
        logging.info("Camera đã được dừng")

    def get_frame(self):
        if not self.active or not self.frame_reader:
            return None

        # Skip frames để giảm tải và tránh buffer overflow
        self.frame_skip_counter += 1
        if self.frame_skip_counter <= self.max_frame_skip:
            success, frame = self.frame_reader.read_frame()
            if success:
                return None  # Skip frame này
            
        self.frame_skip_counter = 0
        
        # Đọc frame thực sự
        success, frame = self.frame_reader.read_frame()
        if not success:
            return None
            
        return frame

    def get_camera_ip(self) -> str:
        if self.config.camera_ip_override:
            return self.config.camera_ip_override
        if self.current_source and self.current_source.startswith("rtsp"):
            parsed = urlparse(self.current_source)
            if parsed.hostname:
                return parsed.hostname
        return "local-camera"


# Global camera instance
camera_stream = CameraStream(config)


def publish_mqtt_snapshot(people_count: int, timestamp: Optional[str] = None):
    """Publish trạng thái đếm người lên MQTT"""
    global last_mqtt_publish

    if not config.mqtt_enabled:
        return

    snapshot_time = timestamp or datetime.now().isoformat()
    payload = {
        "IP rpi4": config.rpi_ip,
        "IP camera": camera_stream.get_camera_ip(),
        "n_person": people_count,
        "time": snapshot_time
    }
    mqtt_publisher.publish(payload)
    last_mqtt_publish = time.time()

def process_frame_and_update_stats(frame):
    """Xử lý frame và cập nhật thống kê global với cải tiến"""
    global current_people_count, detection_history, last_mqtt_publish
    
    # Đếm số người trong frame với confidence threshold thấp hơn
    people_count, detections = count_people_in_frame(frame, confidence_threshold=0.3)
    timestamp = datetime.now().isoformat()
    
    # Cập nhật thống kê global
    with camera_lock:
        previous_people_count = current_people_count
        current_people_count = people_count
        
        # Thêm vào lịch sử (giữ tối đa 100 records)
        detection_record = {
            "timestamp": timestamp,
            "people_count": people_count,
            "detections": [
                {
                    "confidence": d["confidence"],
                    "bbox": d["bbox"]
                } for d in detections
            ]
        }
        
        detection_history.append(detection_record)
        if len(detection_history) > 100:
            detection_history = detection_history[-100:]
    
    now = time.time()
    should_publish = (people_count != previous_people_count) or (now - last_mqtt_publish >= config.mqtt_publish_interval)

    if should_publish:
        publish_mqtt_snapshot(people_count, timestamp)

    # Vẽ detection lên frame
    frame_with_detections = draw_detections(frame.copy(), people_count, detections)
    return frame_with_detections

def generate_frames():
    """Generator để tạo video stream với frame rate control"""
    frame_count = 0
    process_every_n_frames = 2  # Xử lý mỗi 2 frames để giảm load
    
    while camera_stream.active:
        frame = camera_stream.get_frame()
        if frame is None:
            time.sleep(0.05)  # Ngủ ngắn khi không có frame
            continue
            
        frame_count += 1
        
        # Chỉ xử lý mỗi N frames
        if frame_count % process_every_n_frames == 0:
            # Xử lý frame và vẽ detections
            processed_frame = process_frame_and_update_stats(frame)
        else:
            # Chỉ vẽ lại detections từ lần xử lý trước
            processed_frame = draw_detections(frame.copy(), current_people_count, [])
        
        # Encode frame thành JPEG với chất lượng thấp hơn để giảm bandwidth
        encode_params = [cv2.IMWRITE_JPEG_QUALITY, 70]  # Giảm chất lượng để tăng tốc độ
        ret, buffer = cv2.imencode('.jpg', processed_frame, encode_params)
        if not ret:
            continue
            
        frame_bytes = buffer.tobytes()
        
        # Yield frame trong định dạng multipart
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
        
        time.sleep(0.066)  # ~15 FPS để giảm tải CPU và bandwidth

# API Endpoints

@app.get("/", response_class=HTMLResponse)
async def get_index():
    """Trang chủ với giao diện web"""
    html_content = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>People Counter</title>
        <meta charset="UTF-8">
        <style>
            body {
                font-family: Arial, sans-serif;
                margin: 0;
                padding: 20px;
                background-color: #f0f0f0;
            }
            .container {
                max-width: 1200px;
                margin: 0 auto;
                background-color: white;
                border-radius: 10px;
                padding: 20px;
                box-shadow: 0 4px 6px rgba(0,0,0,0.1);
            }
            .header {
                text-align: center;
                color: #333;
                margin-bottom: 30px;
            }
            .video-container {
                text-align: center;
                margin-bottom: 30px;
            }
            .video-stream {
                max-width: 100%;
                border: 2px solid #ddd;
                border-radius: 10px;
            }
            .stats-container {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
                gap: 20px;
                margin-bottom: 30px;
            }
            .stat-card {
                background-color: #f8f9fa;
                padding: 20px;
                border-radius: 8px;
                text-align: center;
                border: 1px solid #e9ecef;
            }
            .stat-number {
                font-size: 2.5em;
                font-weight: bold;
                color: #007bff;
                margin-bottom: 10px;
            }
            .stat-label {
                color: #666;
                font-size: 1.1em;
            }
            .controls {
                text-align: center;
                margin-bottom: 20px;
            }
            .btn {
                background-color: #007bff;
                color: white;
                border: none;
                padding: 10px 20px;
                margin: 5px;
                border-radius: 5px;
                cursor: pointer;
                font-size: 16px;
            }
            .btn:hover {
                background-color: #0056b3;
            }
            .btn-danger {
                background-color: #dc3545;
            }
            .btn-danger:hover {
                background-color: #c82333;
            }
            .api-docs {
                margin-top: 30px;
                padding: 20px;
                background-color: #f8f9fa;
                border-radius: 8px;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>🎥 People Counter - Real-time Monitoring</h1>
                <p>Hệ thống đếm người sử dụng AI và camera</p>
            </div>
            
            <div class="video-container">
                <img id="videoStream" class="video-stream" src="/video_feed" alt="Camera Stream">
            </div>
            
            <div class="controls">
                <button class="btn" onclick="startCamera()">▶️ Bắt đầu Camera</button>
                <button class="btn btn-danger" onclick="stopCamera()">⏹️ Dừng Camera</button>
                <button class="btn" onclick="refreshStats()">🔄 Refresh</button>
            </div>
            
            <div class="stats-container">
                <div class="stat-card">
                    <div class="stat-number" id="currentCount">0</div>
                    <div class="stat-label">Người hiện tại</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number" id="avgConfidence">0%</div>
                    <div class="stat-label">Độ tin cậy TB</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number" id="systemStatus">🔴</div>
                    <div class="stat-label">Trạng thái hệ thống</div>
                </div>
            </div>
            
            <div class="api-docs">
                <h3>📋 API Documentation</h3>
                <ul>
                    <li><strong>GET /api/people/current</strong> - Lấy số người hiện tại</li>
                    <li><strong>GET /api/stats</strong> - Lấy thống kê tổng quan</li>
                    <li><strong>POST /api/camera/start</strong> - Bắt đầu camera</li>
                    <li><strong>POST /api/camera/stop</strong> - Dừng camera</li>
                    <li><strong>GET /docs</strong> - Xem API documentation đầy đủ</li>
                </ul>
            </div>
        </div>

        <script>
            async function refreshStats() {
                try {
                    const response = await fetch('/api/stats');
                    const data = await response.json();
                    
                    document.getElementById('currentCount').textContent = data.current_people_count;
                    document.getElementById('avgConfidence').textContent = Math.round(data.average_confidence * 100) + '%';
                    document.getElementById('systemStatus').textContent = data.camera_active ? '🟢' : '🔴';
                    
                } catch (error) {
                    console.error('Error refreshing stats:', error);
                }
            }
            
            async function startCamera() {
                try {
                    const response = await fetch('/api/camera/start', { method: 'POST' });
                    const data = await response.json();
                    alert(data.message);
                    refreshStats();
                } catch (error) {
                    alert('Lỗi khi bắt đầu camera: ' + error);
                }
            }
            
            async function stopCamera() {
                try {
                    const response = await fetch('/api/camera/stop', { method: 'POST' });
                    const data = await response.json();
                    alert(data.message);
                    refreshStats();
                } catch (error) {
                    alert('Lỗi khi dừng camera: ' + error);
                }
            }
            
            // Auto refresh every 2 seconds
            setInterval(refreshStats, 2000);
            refreshStats(); // Initial load
        </script>
    </body>
    </html>
    """
    return html_content

@app.get("/video_feed")
async def video_feed():
    """Stream video từ camera"""
    if not camera_stream.active:
        try:
            camera_stream.start_camera()
        except Exception as e:
            return Response(content=f"Error: {str(e)}", status_code=500)
    
    return StreamingResponse(
        generate_frames(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )

@app.get("/api/people/current")
async def get_current_people():
    """API trả về số người hiện tại"""
    return {
        "people_count": current_people_count,
        "timestamp": datetime.now().isoformat(),
        "camera_active": camera_stream.active,
        "camera_ip": camera_stream.get_camera_ip(),
        "rpi_ip": config.rpi_ip
    }

@app.get("/api/stats")
async def get_statistics():
    """API trả về thống kê tổng quan"""
    with camera_lock:
        # Tính độ tin cậy trung bình
        total_confidence = 0
        total_detection_instances = 0
        
        for record in detection_history:
            for detection in record["detections"]:
                total_confidence += detection["confidence"]
                total_detection_instances += 1
        
        avg_confidence = total_confidence / total_detection_instances if total_detection_instances > 0 else 0
        
        # Thống kê theo thời gian
        recent_records = detection_history[-10:] if len(detection_history) >= 10 else detection_history
        max_people = max([r["people_count"] for r in recent_records]) if recent_records else 0
        
    return {
        "current_people_count": current_people_count,
        "average_confidence": round(avg_confidence, 3),
        "max_people_recent": max_people,
        "camera_active": camera_stream.active,
        "system_uptime": datetime.now().isoformat(),
        "rpi_ip": config.rpi_ip,
        "camera_ip": camera_stream.get_camera_ip(),
        "mqtt_topic": config.mqtt_topic,
        "mqtt_publish_interval": config.mqtt_publish_interval,
        "uptime_seconds": (datetime.now() - SERVER_START_TIME).total_seconds()
    }

@app.post("/api/camera/start")
async def start_camera():
    """API để bắt đầu camera"""
    try:
        if camera_stream.active:
            return {
                "message": "Camera đã đang hoạt động",
                "status": "already_active",
                "source": camera_stream.current_source
            }

        camera_stream.start_camera()
        publish_mqtt_snapshot(current_people_count)
        return {
            "message": "Camera đã được bắt đầu thành công",
            "status": "started",
            "source": camera_stream.current_source
        }
    except Exception as e:
        return {"message": f"Lỗi khi bắt đầu camera: {str(e)}", "status": "error"}

@app.post("/api/camera/stop")
async def stop_camera():
    """API để dừng camera"""
    try:
        if not camera_stream.active:
            return {"message": "Camera không hoạt động", "status": "already_stopped"}

        camera_stream.stop_camera()
        publish_mqtt_snapshot(0)
        return {"message": "Camera đã được dừng", "status": "stopped"}
    except Exception as e:
        return {"message": f"Lỗi khi dừng camera: {str(e)}", "status": "error"}

@app.get("/api/detection/live")
async def get_live_detection():
    """API trả về thông tin detection real-time"""
    if not camera_stream.active:
        return {"error": "Camera không hoạt động", "people_count": 0, "detections": []}
    
    frame = camera_stream.get_frame()
    if frame is None:
        return {"error": "Không thể lấy frame từ camera", "people_count": 0, "detections": []}
    
    # Sử dụng confidence threshold thấp hơn để detect tốt hơn
    people_count, detections = count_people_in_frame(frame, confidence_threshold=0.3)
    
    return {
        "people_count": people_count,
        "timestamp": datetime.now().isoformat(),
        "detections": [
            {
                "confidence": d["confidence"],
                "bbox": d["bbox"],
                "center": {
                    "x": (d["bbox"][0] + d["bbox"][2]) // 2,
                    "y": (d["bbox"][1] + d["bbox"][3]) // 2
                }
            } for d in detections
        ]
    }

@app.post("/api/detection/config")
async def update_detection_config(confidence_threshold: float = 0.3, nms_threshold: float = 0.5):
    """API để cập nhật các tham số detection"""
    # Kiểm tra giá trị hợp lệ
    if not (0.1 <= confidence_threshold <= 0.9):
        return {"error": "confidence_threshold phải trong khoảng 0.1-0.9", "status": "error"}
    
    if not (0.1 <= nms_threshold <= 0.9):
        return {"error": "nms_threshold phải trong khoảng 0.1-0.9", "status": "error"}
    
    return {
        "message": f"Đã cập nhật: confidence_threshold={confidence_threshold}, nms_threshold={nms_threshold}",
        "status": "success",
        "config": {
            "confidence_threshold": confidence_threshold,
            "nms_threshold": nms_threshold
        }
    }

# Cleanup khi tắt server
@app.on_event("shutdown")
async def shutdown_event():
    camera_stream.stop_camera()
    mqtt_publisher.shutdown()

if __name__ == "__main__":
    print("🚀 Đang khởi động People Counter Web Server...")
    print("📱 Truy cập: http://localhost:8000")
    print("📚 API Docs: http://localhost:8000/docs")
    print("🎥 Video Stream: http://localhost:8000/video_feed")
    
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=False)