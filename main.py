import numpy as np
import tensorflow as tf
from PIL import Image
import cv2
import time

# Load TFLite model
interpreter = tf.lite.Interpreter(model_path="models/efficientdet_lite0.tflite")
interpreter.allocate_tensors()

# Lấy input/output details
input_details = interpreter.get_input_details()
output_details = interpreter.get_output_details()

# In thông tin về model để debug
print("=== Thông tin Model ===")
print(f"Input shape: {input_details[0]['shape']}")
print(f"Input dtype: {input_details[0]['dtype']}")
print(f"Số lượng outputs: {len(output_details)}")
for i, output in enumerate(output_details):
    print(f"Output {i} shape: {output['shape']}")
    print(f"Output {i} dtype: {output['dtype']}")
print("=======================")

# Non-Maximum Suppression để loại bỏ các detections trùng lặp
def apply_nms(detections, iou_threshold=0.5):
    """Áp dụng Non-Maximum Suppression để loại bỏ các bounding box trùng lặp"""
    if len(detections) == 0:
        return detections
    
    # Chuyển đổi thành arrays để xử lý
    boxes = np.array([d['bbox'] for d in detections])
    scores = np.array([d['confidence'] for d in detections])
    
    # Tính diện tích các boxes
    x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    areas = (x2 - x1 + 1) * (y2 - y1 + 1)
    
    # Sắp xếp theo confidence scores
    order = scores.argsort()[::-1]
    
    keep = []
    while len(order) > 0:
        # Lấy detection có confidence cao nhất
        i = order[0]
        keep.append(i)
        
        if len(order) == 1:
            break
            
        # Tính IoU với các detections còn lại
        xx1 = np.maximum(x1[i], x1[order[1:]])
        yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]])
        yy2 = np.minimum(y2[i], y2[order[1:]])
        
        w = np.maximum(0.0, xx2 - xx1 + 1)
        h = np.maximum(0.0, yy2 - yy1 + 1)
        inter = w * h
        
        ovr = inter / (areas[i] + areas[order[1:]] - inter)
        
        # Giữ lại những detections có IoU < threshold
        inds = np.where(ovr <= iou_threshold)[0]
        order = order[inds + 1]
    
    return [detections[i] for i in keep]

# Hàm đếm số người và trả về detections (đã cải tiến)
def count_people_in_frame(frame, confidence_threshold=0.3, nms_threshold=0.5):
    """Đếm số người trong frame và trả về tất cả detections với NMS"""
    # Chuyển đổi BGR (OpenCV) sang RGB (PIL)
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    img = Image.fromarray(rgb_frame).resize((320, 320))  # Model mong đợi 320x320
    
    # Lưu kích thước gốc để scale bounding boxes
    original_height, original_width = frame.shape[:2]
    
    # Kiểm tra kiểu dữ liệu input mong đợi
    input_dtype = input_details[0]['dtype']
    
    if input_dtype == np.uint8:
        # Model mong đợi UINT8 (0-255)
        img_array = np.array(img).astype(np.uint8)
    else:
        # Model mong đợi FLOAT32 (0-1)
        img_array = np.array(img).astype(np.float32) / 255.0
    
    img_array = np.expand_dims(img_array, axis=0)

    interpreter.set_tensor(input_details[0]['index'], img_array)
    interpreter.invoke()
    
    # Lấy outputs từ model
    if len(output_details) >= 4:  # EfficientDet standard outputs
        boxes = interpreter.get_tensor(output_details[0]['index'])[0]  # [N, 4]
        classes = interpreter.get_tensor(output_details[1]['index'])[0]  # [N]
        scores = interpreter.get_tensor(output_details[2]['index'])[0]  # [N]
        num_detections = int(interpreter.get_tensor(output_details[3]['index'])[0])  # scalar
    else:
        # Fallback cho formats khác
        output_data = interpreter.get_tensor(output_details[0]['index'])[0]
        if len(output_data.shape) == 2 and output_data.shape[1] >= 6:
            # Format [N, 6] hoặc tương tự: [x1, y1, x2, y2, confidence, class]
            boxes = output_data[:, :4]
            scores = output_data[:, 4]
            classes = output_data[:, 5] if output_data.shape[1] > 5 else np.zeros(len(scores))
            num_detections = len(scores)
        else:
            return 0, []
    
    people_detections = []
    
    # Duyệt qua tất cả detections với confidence threshold thấp hơn
    for i in range(min(num_detections, len(scores))):
        if scores[i] > confidence_threshold:
            class_id = int(classes[i])
            
            # Class 0 thường là "person" trong COCO dataset
            if class_id == 0:  # Person class
                # Scale bounding box về kích thước gốc
                y1, x1, y2, x2 = boxes[i]
                
                # Chuyển từ tọa độ normalized (0-1) về pixel coordinates
                x1 = int(x1 * original_width)
                y1 = int(y1 * original_height) 
                x2 = int(x2 * original_width)
                y2 = int(y2 * original_height)
                
                # Kiểm tra bbox hợp lệ
                if x2 > x1 and y2 > y1:
                    detection = {
                        'bbox': [x1, y1, x2, y2],
                        'confidence': float(scores[i]),
                        'class_id': class_id
                    }
                    people_detections.append(detection)
    
    # Áp dụng Non-Maximum Suppression để loại bỏ duplicates
    if len(people_detections) > 1:
        people_detections = apply_nms(people_detections, nms_threshold)
    
    return len(people_detections), people_detections

# Hàm vẽ bounding boxes và thông tin lên frame
def draw_detections(frame, people_count, detections):
    """Vẽ bounding boxes và thông tin số người lên frame"""
    # Vẽ số lượng người ở góc trên trái
    text = f"So nguoi: {people_count}"
    cv2.putText(frame, text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 
               1, (0, 255, 0), 2, cv2.LINE_AA)
    
    # Vẽ bounding box cho mỗi người
    for i, detection in enumerate(detections):
        x1, y1, x2, y2 = detection['bbox']
        confidence = detection['confidence']
        
        # Vẽ rectangle
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
        
        # Vẽ label với confidence
        label = f"Person {i+1}: {confidence:.2f}"
        label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)[0]
        
        # Vẽ background cho text
        cv2.rectangle(frame, (x1, y1 - label_size[1] - 10), 
                     (x1 + label_size[0], y1), (0, 255, 0), -1)
        
        # Vẽ text
        cv2.putText(frame, label, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 
                   0.5, (0, 0, 0), 2, cv2.LINE_AA)
    
    return frame

# Hàm chụp ảnh từ camera và lưu file
def capture_image_from_camera(save_path="captured_image.jpg"):
    """Chụp một ảnh từ camera và lưu vào file"""
    cap = cv2.VideoCapture(0)
    
    if not cap.isOpened():
        print("Lỗi: Không thể mở camera!")
        return False
    
    print("Nhấn SPACE để chụp ảnh, nhấn 'q' để thoát")
    
    while True:
        ret, frame = cap.read()
        
        if not ret:
            print("Lỗi: Không thể đọc frame từ camera!")
            break
        
        # Đếm số người trong preview với confidence threshold thấp hơn
        people_count, detections = count_people_in_frame(frame, confidence_threshold=0.3)
        
        # Vẽ thông tin lên preview
        preview_frame = draw_detections(frame.copy(), people_count, detections)
        cv2.putText(preview_frame, "Nhan SPACE de chup anh, Q de thoat", 
                   (10, preview_frame.shape[0] - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.imshow('Camera Preview', preview_frame)
        
        key = cv2.waitKey(1) & 0xFF
        if key == ord(' '):  # Space để chụp
            cv2.imwrite(save_path, frame)
            print(f"Đã lưu ảnh: {save_path}")
            cap.release()
            cv2.destroyAllWindows()
            return True
        elif key == ord('q'):  # Q để thoát
            break
    
    cap.release()
    cv2.destroyAllWindows()
    return False

# Hàm dự đoán từ file ảnh (giữ lại cho tương thích)
def predict_tflite_from_file(image_path):
    """Dự đoán từ file ảnh"""
    # Đọc ảnh bằng OpenCV để giữ nguyên format
    frame = cv2.imread(image_path)
    if frame is None:
        raise FileNotFoundError(f"Không thể đọc file ảnh: {image_path}")
    
    # Sử dụng hàm đếm người
    people_count, detections = count_people_in_frame(frame)
    
    if people_count > 0:
        return f"Phát hiện {people_count} người", detections[0]['confidence'] if detections else 0.0, detections
    else:
        return "Không phát hiện người nào", 0.0, []

# Hàm chính sử dụng camera để đếm người
def run_camera_detection():
    # Khởi tạo camera (0 là camera mặc định)
    cap = cv2.VideoCapture(0)
    
    if not cap.isOpened():
        print("Lỗi: Không thể mở camera!")
        return
    
    print("Nhấn 'q' để thoát")
    print("Camera đang hoạt động - đếm số người...")
    
    try:
        while True:
            # Đọc frame từ camera
            ret, frame = cap.read()
            
            if not ret:
                print("Lỗi: Không thể đọc frame từ camera!")
                break
            
            # Đếm số người trong frame với confidence threshold thấp hơn
            people_count, detections = count_people_in_frame(frame, confidence_threshold=0.3)
            
            # Vẽ bounding boxes và thông tin lên frame
            frame_with_detections = draw_detections(frame.copy(), people_count, detections)
            
            # Hiển thị frame
            cv2.imshow('People Counter', frame_with_detections)
            
            # In kết quả ra console
            if people_count > 0:
                confidence_scores = [d['confidence'] for d in detections]
                avg_confidence = sum(confidence_scores) / len(confidence_scores)
                print(f"Phát hiện {people_count} người - Độ tin cậy trung bình: {avg_confidence:.4f}")
            else:
                print("Không phát hiện người nào")
            
            # Nhấn 'q' để thoát
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
                
    except KeyboardInterrupt:
        print("\nDừng chương trình...")
    
    finally:
        # Giải phóng tài nguyên
        cap.release()
        cv2.destroyAllWindows()

# Demo với nhiều lựa chọn - Đếm số người
if __name__ == "__main__":
    print("=== CHƯƠNG TRÌNH ĐẾM NGƯỜI ===")
    print("Chọn chế độ:")
    print("1. Real-time đếm người với camera (nhấn 'q' để thoát)")
    print("2. Chụp ảnh từ camera và đếm người")
    print("3. Đếm người từ file ảnh")
    
    try:
        choice = input("Nhập lựa chọn (1/2/3): ").strip()
        
        if choice == "1":
            print("Bắt đầu đếm người real-time...")
            run_camera_detection()
            
        elif choice == "2":
            print("Chế độ chụp ảnh và đếm người...")
            if capture_image_from_camera("captured.jpg"):
                result, confidence, detections = predict_tflite_from_file("captured.jpg")
                print(f"\n{result}")
                if isinstance(detections, list) and len(detections) > 0:
                    print("Chi tiết từng người được phát hiện:")
                    for i, detection in enumerate(detections):
                        print(f"  Người {i+1}: Độ tin cậy {detection['confidence']:.4f}")
            
        elif choice == "3":
            image_path = input("Nhập đường dẫn file ảnh: ").strip()
            try:
                result, confidence, detections = predict_tflite_from_file(image_path)
                print(f"\n{result}")
                if isinstance(detections, list) and len(detections) > 0:
                    print("Chi tiết từng người được phát hiện:")
                    for i, detection in enumerate(detections):
                        print(f"  Người {i+1}: Độ tin cậy {detection['confidence']:.4f}")
                        
                    # Hiển thị ảnh với bounding boxes
                    frame = cv2.imread(image_path)
                    if frame is not None:
                        people_count, _ = count_people_in_frame(frame)
                        frame_with_detections = draw_detections(frame, people_count, detections)
                        cv2.imshow('Ket qua dem nguoi', frame_with_detections)
                        print("Nhấn phím bất kỳ để đóng ảnh...")
                        cv2.waitKey(0)
                        cv2.destroyAllWindows()
                        
            except FileNotFoundError:
                print(f"Lỗi: Không tìm thấy file {image_path}")
            except Exception as e:
                print(f"Lỗi khi xử lý ảnh: {e}")
                
        else:
            print("Lựa chọn không hợp lệ!")
            
    except KeyboardInterrupt:
        print("\nChương trình đã dừng.")
    except Exception as e:
        print(f"Lỗi: {e}")
