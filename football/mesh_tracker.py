import cv2
import mediapipe as mp
import numpy as np

# 初始化MediaPipe人脸网格模块
mp_face_mesh = mp.solutions.face_mesh
face_mesh = mp_face_mesh.FaceMesh(
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5,
    max_num_faces=1,  # 检测的最大人脸数量
    refine_landmarks=True  # 启用虹膜和嘴唇精细化检测
)

# 初始化绘图工具
mp_drawing = mp.solutions.drawing_utils
drawing_spec = mp_drawing.DrawingSpec(thickness=1, circle_radius=1, color=(0, 255, 0))

# 启动摄像头
cap = cv2.VideoCapture(0)

while cap.isOpened():
    success, image = cap.read()
    if not success:
        print("摄像头未连接")
        continue

    # 将图像转换为RGB格式
    image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    
    # 处理图像并获取面部网格
    results = face_mesh.process(image)
    
    # 转换回BGR格式以便OpenCV显示
    image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
    
    # 检测到面部时绘制网格
    if results.multi_face_landmarks:
        for face_landmarks in results.multi_face_landmarks:
            # 绘制所有468个关键点
            mp_drawing.draw_landmarks(
                image=image,
                landmark_list=face_landmarks,
                connections=mp_face_mesh.FACEMESH_TESSELATION,  # 完整网格
                landmark_drawing_spec=drawing_spec,
                connection_drawing_spec=drawing_spec
            )
            
            # 绘制虹膜（眼睛内部）
            mp_drawing.draw_landmarks(
                image=image,
                landmark_list=face_landmarks,
                connections=mp_face_mesh.FACEMESH_IRISES,  # 虹膜连接
                landmark_drawing_spec=None,
                connection_drawing_spec=mp_drawing.DrawingSpec(color=(255, 0, 0), thickness=1)
            )
            
            # 绘制嘴唇轮廓（更精细化的连接）
            mp_drawing.draw_landmarks(
                image=image,
                landmark_list=face_landmarks,
                connections=mp_face_mesh.FACEMESH_LIPS,  # 嘴唇连接
                landmark_drawing_spec=None,
                connection_drawing_spec=mp_drawing.DrawingSpec(color=(0, 0, 255), thickness=1)
            )
            
            # 获取并显示头部姿态（简单的3D效果）
            img_h, img_w, _ = image.shape
            mesh_points = np.array([
                [lm.x * img_w, lm.y * img_h] 
                for lm in face_landmarks.landmark
            ])
            
            # 使用关键点计算简单的头部姿态
            nose_tip = mesh_points[1]  # 鼻尖点
            chin = mesh_points[152]     # 下巴点
            left_eye = mesh_points[33]  # 左眼外侧
            right_eye = mesh_points[263]  # 右眼外侧
            
            # 绘制姿态指示线
            cv2.line(image, tuple(nose_tip.astype(int)), tuple(chin.astype(int)), (0, 255, 255), 2)
            cv2.line(image, tuple(left_eye.astype(int)), tuple(right_eye.astype(int)), (255, 255, 0), 1)
    
    # 显示FPS
    fps = cap.get(cv2.CAP_PROP_FPS)
    cv2.putText(image, f'FPS: {int(fps)}', (10, 30), 
                cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
    
    # 显示图像
    cv2.imshow('Face Mesh', image)
    
    # 按'q'退出
    if cv2.waitKey(5) & 0xFF == ord('q'):
        break

# 释放资源
cap.release()
cv2.destroyAllWindows()