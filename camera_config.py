"""
Cấu hình tối ưu cho camera để giảm lỗi H264 và cải thiện performance
"""
import cv2
import logging

def setup_camera_optimal(camera_source, is_rtsp=False):
    """
    Thiết lập camera với các tham số tối ưu để giảm lỗi H264
    
    Args:
        camera_source: Nguồn camera (int cho USB, string cho RTSP)
        is_rtsp: True nếu là RTSP stream
    
    Returns:
        cv2.VideoCapture object hoặc None nếu thất bại
    """
    try:
        if is_rtsp:
            # Cấu hình cho RTSP stream
            cap = cv2.VideoCapture(camera_source, cv2.CAP_FFMPEG)
            
            # Thiết lập các thuộc tính để giảm lỗi H264
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Giảm buffer size xuống 1
            cap.set(cv2.CAP_PROP_FPS, 10)        # Giảm FPS xuống 10
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            
            # Các tham số FFmpeg để giảm latency và lỗi
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc('M', 'J', 'P', 'G'))
            
        else:
            # Cấu hình cho USB camera
            cap = cv2.VideoCapture(camera_source)
            
            if not cap.isOpened():
                logging.error(f"Không thể mở camera {camera_source}")
                return None
                
            # Thiết lập các thuộc tính camera
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            cap.set(cv2.CAP_PROP_FPS, 15)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc('M', 'J', 'P', 'G'))
            
            # Thiết lập auto exposure và white balance
            cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)
            cap.set(cv2.CAP_PROP_EXPOSURE, -6)  # Exposure thấp để tăng tốc độ
            
        # Test đọc frame để đảm bảo camera hoạt động
        ret, frame = cap.read()
        if not ret:
            logging.error("Camera mở được nhưng không đọc được frame")
            cap.release()
            return None
            
        logging.info(f"Camera đã được thiết lập thành công: {camera_source}")
        return cap
        
    except Exception as e:
        logging.error(f"Lỗi khi thiết lập camera {camera_source}: {e}")
        return None

def get_optimal_camera_settings():
    """Trả về các thiết lập camera tối ưu"""
    return {
        'buffer_size': 1,
        'fps': 15,
        'width': 640,
        'height': 480,
        'fourcc': 'MJPG',
        'auto_exposure': 0.25,
        'exposure': -6
    }

def apply_camera_settings(cap, settings=None):
    """
    Áp dụng các thiết lập camera
    
    Args:
        cap: cv2.VideoCapture object
        settings: dict các thiết lập, None để sử dụng default
    """
    if settings is None:
        settings = get_optimal_camera_settings()
    
    try:
        cap.set(cv2.CAP_PROP_BUFFERSIZE, settings.get('buffer_size', 1))
        cap.set(cv2.CAP_PROP_FPS, settings.get('fps', 15))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, settings.get('width', 640))
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, settings.get('height', 480))
        
        if settings.get('fourcc') == 'MJPG':
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc('M', 'J', 'P', 'G'))
            
        if 'auto_exposure' in settings:
            cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, settings['auto_exposure'])
            
        if 'exposure' in settings:
            cap.set(cv2.CAP_PROP_EXPOSURE, settings['exposure'])
            
        logging.info("Đã áp dụng thiết lập camera thành công")
        
    except Exception as e:
        logging.warning(f"Không thể áp dụng một số thiết lập camera: {e}")

class RobustFrameReader:
    """
    Lớp đọc frame robust với error handling tốt hơn
    """
    def __init__(self, camera_source, is_rtsp=False, max_retries=3):
        self.camera_source = camera_source
        self.is_rtsp = is_rtsp
        self.max_retries = max_retries
        self.cap = None
        self.retry_count = 0
        self.consecutive_failures = 0
        self.max_consecutive_failures = 10
        
    def initialize(self):
        """Khởi tạo camera"""
        self.cap = setup_camera_optimal(self.camera_source, self.is_rtsp)
        if self.cap is not None:
            self.retry_count = 0
            self.consecutive_failures = 0
            return True
        return False
    
    def read_frame(self):
        """
        Đọc frame với error handling
        
        Returns:
            tuple: (success, frame)
        """
        if self.cap is None:
            if not self.initialize():
                return False, None
        
        try:
            ret, frame = self.cap.read()
            
            if not ret:
                self.consecutive_failures += 1
                
                if self.consecutive_failures >= self.max_consecutive_failures:
                    logging.warning("Quá nhiều frame lỗi liên tiếp, thử khởi tạo lại camera")
                    self.reinitialize()
                    
                return False, None
            
            # Reset failure counter khi đọc thành công
            self.consecutive_failures = 0
            return True, frame
            
        except Exception as e:
            logging.error(f"Lỗi khi đọc frame: {e}")
            self.consecutive_failures += 1
            return False, None
    
    def reinitialize(self):
        """Khởi tạo lại camera khi gặp lỗi"""
        if self.retry_count >= self.max_retries:
            logging.error("Đã vượt quá số lần thử lại tối đa")
            return False
            
        logging.info(f"Khởi tạo lại camera (lần {self.retry_count + 1}/{self.max_retries})")
        
        if self.cap:
            self.cap.release()
            
        self.retry_count += 1
        return self.initialize()
    
    def release(self):
        """Giải phóng tài nguyên camera"""
        if self.cap:
            self.cap.release()
            self.cap = None