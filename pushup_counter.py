import cv2
import numpy as np
from ultralytics import YOLO

# Load model
model = YOLO('pushup_model_ver1.pt')

# Keypoint indices
KP_NAMES = ['R_Hip', 'R_Shoulder', 'R_Elbow', 'L_Shoulder', 'L_Hip', 'L_Elbow', 'L_Wrist', 'R_Wrist']
R_WRIST, R_ELBOW, R_SHOULDER = 7, 2, 1
L_WRIST, L_ELBOW, L_SHOULDER = 6, 5, 3

def calculate_angle(a, b, c):
    a, b, c = np.array(a), np.array(b), np.array(c)
    radians = np.arctan2(c[1]-b[1], c[0]-b[0]) - np.arctan2(a[1]-b[1], a[0]-b[0])
    angle = np.abs(np.degrees(radians))
    if angle > 180:
        angle = 360 - angle
    return angle

# Pushup counter state
counter = 0
stage = None  # 'up' or 'down'

cap = cv2.VideoCapture(0)
print("Starting... Press Q to quit")

while cap.isOpened():
    ret, frame = cap.read()
    if not ret:
        break

    results = model(frame, conf=0.4, verbose=False)

    for result in results:
        if result.keypoints is None:
            continue

        for person in result.keypoints.data:
            kps = person.cpu().numpy()

            # Use the arm with higher elbow confidence (profile view fix)
            r_conf = kps[R_ELBOW][2]
            l_conf = kps[L_ELBOW][2]

            if r_conf >= l_conf:
                wrist    = kps[R_WRIST][:2]
                elbow    = kps[R_ELBOW][:2]
                shoulder = kps[R_SHOULDER][:2]
                elbow_idx = R_ELBOW
            else:
                wrist    = kps[L_WRIST][:2]
                elbow    = kps[L_ELBOW][:2]
                shoulder = kps[L_SHOULDER][:2]
                elbow_idx = L_ELBOW

            angle = calculate_angle(wrist, elbow, shoulder)

            # Count pushups
            if angle > 160:
                stage = 'up'
            if angle < 100 and stage == 'up':  # 100 instead of 90 for profile view
                stage = 'down'
                counter += 1
                print(f"Pushup #{counter}")

            # Draw keypoints with names
            for idx, kp in enumerate(kps):
                x, y, conf = int(kp[0]), int(kp[1]), kp[2]
                if conf > 0.3:
                    cv2.circle(frame, (x, y), 5, (0, 255, 0), -1)
                    cv2.putText(frame, KP_NAMES[idx], (x-10, y-10),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1)

            # Draw elbow angle
            ex, ey = int(kps[elbow_idx][0]), int(kps[elbow_idx][1])
            cv2.putText(frame, f"{int(angle)}", (ex, ey),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)

    # Draw counter and stage
    cv2.rectangle(frame, (0, 0), (250, 80), (0, 0, 0), -1)
    cv2.putText(frame, f"Pushups: {counter}", (10, 35),
                cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
    cv2.putText(frame, f"Stage: {stage}", (10, 65),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

    cv2.imshow('Pushup Counter', frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
print(f"Total pushups: {counter}")