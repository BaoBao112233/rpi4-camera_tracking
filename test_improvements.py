#!/usr/bin/env python3
"""
Script test cải tiến để kiểm tra detection và giảm lỗi H264
"""
import cv2
import numpy as np
import time
import logging
from datetime import datetime
import sys
import os

# Thêm thư mục hiện tại vào path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

try:
    from camera_config import RobustFrameReader, setup_camera_optimal
    print("✅ Import camera_config thành công")
except ImportError as e:
    print(f"❌ Lỗi import camera_config: {e}")
    
try:
    from main import count_people_in_frame, draw_detections
    print("✅ Import main functions thành công")
except ImportError as e:
    print(f"❌ Lỗi import main functions: {e}")
    print("Sẽ sử dụng dummy function")
    
    def count_people_in_frame(frame, confidence_threshold=0.3):
        # Dummy function trả về số ngẫu nhiên để test
        import random
        return random.randint(0, 5), []
    
    def draw_detections(frame, people_count, detections):
        # Dummy function vẽ text lên frame
        cv2.putText(frame, f"Dummy: {people_count} nguoi", (10, 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        return frame

# Setup logging
logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s %(message)s")

def test_camera_basic():
    """Test camera cơ bản"""
    print("\n=== TEST CAMERA CƠ BẢN ===")
    
    # Thử camera USB đầu tiên
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("❌ Không thể mở camera USB")
        return False
    
    print("✅ Camera USB mở thành công")
    
    # Thiết lập tối ưu
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    cap.set(cv2.CAP_PROP_FPS, 15)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    
    # Test đọc frame
    ret, frame = cap.read()
    if ret:
        print(f"✅ Đọc frame thành công: {frame.shape}")
        cap.release()
        return True
    else:
        print("❌ Không đọc được frame")
        cap.release()
        return False

def test_robust_camera():
    """Test camera với RobustFrameReader"""
    print("\n=== TEST ROBUST CAMERA READER ===")
    
    try:
        reader = RobustFrameReader(0, is_rtsp=False)
        if reader.initialize():
            print("✅ RobustFrameReader khởi tạo thành công")
            
            # Test đọc vài frame
            for i in range(5):
                success, frame = reader.read_frame()
                if success:
                    print(f"✅ Frame {i+1}: {frame.shape}")
                else:
                    print(f"❌ Frame {i+1}: Lỗi đọc")
                    
            reader.release()
            return True
        else:
            print("❌ RobustFrameReader khởi tạo thất bại")
            return False
            
    except Exception as e:
        print(f"❌ Lỗi RobustFrameReader: {e}")
        return False

def test_detection():
    """Test detection với camera"""
    print("\n=== TEST DETECTION VỚI CAMERA ===")
    
    try:
        reader = RobustFrameReader(0, is_rtsp=False)
        if not reader.initialize():
            print("❌ Không thể khởi tạo camera")
            return False
            
        print("✅ Camera khởi tạo thành công")
        print("Nhấn 'q' để thoát, SPACE để chụp test frame")
        
        frame_count = 0
        while True:
            success, frame = reader.read_frame()
            if not success:
                print("❌ Lỗi đọc frame")
                continue
                
            frame_count += 1
            
            # Test detection mỗi 5 frames
            if frame_count % 5 == 0:
                start_time = time.time()
                people_count, detections = count_people_in_frame(frame, confidence_threshold=0.3)
                detection_time = time.time() - start_time
                
                print(f"Frame {frame_count}: {people_count} người ({detection_time:.3f}s)")
                
                # Vẽ kết quả
                frame_with_detections = draw_detections(frame.copy(), people_count, detections)
                
                # Thêm thông tin performance
                cv2.putText(frame_with_detections, f"Detection: {detection_time:.3f}s", 
                           (10, frame.shape[0] - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            else:
                frame_with_detections = frame
            
            # Hiển thị frame
            cv2.imshow('Test Detection', frame_with_detections)
            
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            elif key == ord(' '):
                # Chụp test frame
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"test_frame_{timestamp}.jpg"
                cv2.imwrite(filename, frame_with_detections)
                print(f"💾 Đã lưu: {filename}")
                
        reader.release()
        cv2.destroyAllWindows()
        return True
        
    except Exception as e:
        print(f"❌ Lỗi test detection: {e}")
        return False

def test_performance():
    """Test performance và tối ưu"""
    print("\n=== TEST PERFORMANCE ===")
    
    try:
        reader = RobustFrameReader(0, is_rtsp=False)
        if not reader.initialize():
            print("❌ Không thể khởi tạo camera")
            return False
            
        print("✅ Bắt đầu test performance (30 giây)")
        
        start_time = time.time()
        frame_count = 0
        detection_count = 0
        total_detection_time = 0
        
        while time.time() - start_time < 30:  # Test 30 giây
            success, frame = reader.read_frame()
            if not success:
                continue
                
            frame_count += 1
            
            # Test detection mỗi 3 frames
            if frame_count % 3 == 0:
                detection_start = time.time()
                people_count, detections = count_people_in_frame(frame, confidence_threshold=0.3)
                detection_time = time.time() - detection_start
                
                total_detection_time += detection_time
                detection_count += 1
                
            time.sleep(0.033)  # ~30 FPS
            
        elapsed_time = time.time() - start_time
        avg_fps = frame_count / elapsed_time
        avg_detection_time = total_detection_time / detection_count if detection_count > 0 else 0
        
        print(f"📊 KẾT QUẢ PERFORMANCE:")
        print(f"   ⏱️  Thời gian test: {elapsed_time:.1f}s")
        print(f"   🎬 Tổng frames: {frame_count}")
        print(f"   📈 FPS trung bình: {avg_fps:.1f}")
        print(f"   🔍 Số lần detection: {detection_count}")
        print(f"   ⚡ Thời gian detection TB: {avg_detection_time:.3f}s")
        
        reader.release()
        return True
        
    except Exception as e:
        print(f"❌ Lỗi test performance: {e}")
        return False

def main():
    """Hàm chính"""
    print("🚀 CHƯƠNG TRÌNH TEST CẢI TIẾN CAMERA TRACKING")
    print("=" * 50)
    
    # Test theo thứ tự
    tests = [
        ("Camera cơ bản", test_camera_basic),
        ("Robust Camera Reader", test_robust_camera),
        ("Detection với Camera", test_detection),
        ("Performance Test", test_performance)
    ]
    
    results = {}
    
    for test_name, test_func in tests:
        print(f"\n🧪 Đang chạy: {test_name}")
        try:
            result = test_func()
            results[test_name] = "✅ PASS" if result else "❌ FAIL"
        except KeyboardInterrupt:
            print(f"\n⚠️  Test '{test_name}' bị gián đoạn bởi người dùng")
            results[test_name] = "⚠️ INTERRUPTED"
            break
        except Exception as e:
            print(f"❌ Lỗi test '{test_name}': {e}")
            results[test_name] = f"❌ ERROR: {e}"
    
    # Hiển thị kết quả
    print("\n" + "=" * 50)
    print("📋 TÓM TẮT KẾT QUẢ TEST:")
    for test_name, result in results.items():
        print(f"   {result} {test_name}")
    
    print("\n💡 LƯU Ý:")
    print("   - Confidence threshold đã giảm từ 0.5 xuống 0.3")
    print("   - Camera buffer size = 1 để giảm latency")
    print("   - FPS giảm xuống 15 để tránh lỗi H264")
    print("   - Có NMS để loại bỏ detection trùng lặp")
    
if __name__ == "__main__":
    main()