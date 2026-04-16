import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import sys

# MediaPipe 0.10.x API
BaseOptions = python.BaseOptions
PoseLandmarker = vision.PoseLandmarker
PoseLandmarkerOptions = vision.PoseLandmarkerOptions
VisionRunningMode = vision.RunningMode
PoseLandmark = vision.PoseLandmark
PoseLandmarksConnections = vision.PoseLandmarksConnections
mp_drawing = vision.drawing_utils

# --- משתנים לספירת שכיבות סמיכה ---
counter = 0          # כמה חזרות
stage = "up"         # המצב הנוכחי של המרפק: "up" או "down"

# פונקציה לחישוב זווית
def calculate_angle(a, b, c):
    a = np.array(a)
    b = np.array(b)
    c = np.array(c)
    radians = np.arctan2(c[1]-b[1], c[0]-b[0]) - np.arctan2(a[1]-b[1], a[0]-b[0])
    angle = np.abs(radians * 180.0 / np.pi)
    if angle > 180.0:
        angle = 360 - angle
    return angle 

# אתחול המודל - וודא שקובץ ה-task נמצא בתיקייה
model_path = 'pose_landmarker.task'
options = PoseLandmarkerOptions(
    base_options=BaseOptions(model_asset_path=model_path),
    running_mode=VisionRunningMode.IMAGE,
    min_pose_detection_confidence=0.5,
    min_pose_presence_confidence=0.5,
    min_tracking_confidence=0.5
)
pose_landmarker = PoseLandmarker.create_from_options(options)

# פתיחת המצלמה
cap = cv2.VideoCapture(0)

print("Starting Super Pushup AI... Press 'q' to exit.")

while cap.isOpened():
    ret, frame = cap.read()
    if not ret:
        continue
    
    # עיבוד תמונה
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
    
    # זיהוי פוזה
    results = pose_landmarker.detect(mp_image)
    
    try:
        if results.pose_landmarks and len(results.pose_landmarks) > 0:
            landmarks = results.pose_landmarks[0]
            
            # שליפת נקודות יד שמאל
            shoulder = [landmarks[PoseLandmark.LEFT_SHOULDER.value].x,
                        landmarks[PoseLandmark.LEFT_SHOULDER.value].y]
            elbow = [landmarks[PoseLandmark.LEFT_ELBOW.value].x,
                     landmarks[PoseLandmark.LEFT_ELBOW.value].y]
            wrist = [landmarks[PoseLandmark.LEFT_WRIST.value].x,
                     landmarks[PoseLandmark.LEFT_WRIST.value].y]
            
            # חישוב הזווית במרפק (ככל שהיד מתיישרת הזווית גדלה)
            angle = calculate_angle(shoulder, elbow, wrist)

            # --- לוגיקת ספירת שכיבות סמיכה ---
            # תנאים טיפוסיים:
            # - "down" כשאנחנו נמוך (מרפק סגור יחסית)
            # - "up" כשאנחנו גבוה (מרפק כמעט ישר)
            down_threshold = 90     # זווית מתחת לערך זה = למטה
            up_threshold = 160      # זווית מעל ערך זה = למעלה

            if angle < down_threshold and stage == "up":
                stage = "down"

            elif angle > up_threshold and stage == "down":
                stage = "up"
                counter += 1
                print(f"Repetitions: {counter}")
            
            # הצגת הזווית ליד המרפק
            h, w, _ = frame.shape
            elbow_pos = tuple(np.multiply(elbow, [w, h]).astype(int))
            cv2.putText(frame, str(int(angle)), 
                        elbow_pos, 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
                       
    except Exception as e:
        pass

    # --- תצוגה ויזואלית של הסופר ---
    # ציור מלבן שחור בפינה העליונה
    cv2.rectangle(frame, (0,0), (250, 80), (0,0,0), -1)
    
    # הצגת טקסט החזרות
    cv2.putText(frame, 'REPS', (15,25), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255,255,255), 1, cv2.LINE_AA)
    cv2.putText(frame, str(counter), 
                (10,70), 
                cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0,255,0), 2, cv2.LINE_AA)
    
    # הצגת הסטטוס (Up/Down)
    cv2.putText(frame, 'STAGE', (100,25), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255,255,255), 1, cv2.LINE_AA)
    cv2.putText(frame, str(stage), 
                (100,70), 
                cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255,255,255), 2, cv2.LINE_AA)

    # ציור השלד
    if results.pose_landmarks and len(results.pose_landmarks) > 0:
        mp_drawing.draw_landmarks(
            frame, results.pose_landmarks[0], PoseLandmarksConnections.POSE_LANDMARKS,
            mp_drawing.DrawingSpec(color=(245,117,66), thickness=2, circle_radius=2), 
            mp_drawing.DrawingSpec(color=(245,66,230), thickness=2, circle_radius=2)
        )

    cv2.imshow('Super Pushup AI - Counter', frame)
    key = cv2.waitKey(1) & 0xFF
    if key in (ord('q'), ord('Q'), 27):  # q / Q / ESC
        break

cap.release()
cv2.destroyAllWindows()