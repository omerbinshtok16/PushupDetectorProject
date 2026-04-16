from flask import Flask, jsonify, Response
import cv2
import numpy as np
import threading
from ultralytics import YOLO
from flask_cors import CORS

app = Flask(__name__)
CORS(app)
model = YOLO('pushup_model_ver1.pt')

# State
counter = 0
stage = None
session_active = False
cap = None
detection_thread = None
current_frame = None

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

def detection_loop():
    global counter, stage, cap, session_active, current_frame
    cap = cv2.VideoCapture(0)
    while session_active:
        ret, frame = cap.read()
        if not ret:
            continue
        results = model(frame, conf=0.3, verbose=False)
        for result in results:
            if result.keypoints is None:
                continue
            for person in result.keypoints.data:
                kps = person.cpu().numpy()
                r_conf = kps[R_ELBOW][2]
                l_conf = kps[L_ELBOW][2]
                if r_conf >= l_conf:
                    wrist, elbow, shoulder = kps[R_WRIST][:2], kps[R_ELBOW][:2], kps[R_SHOULDER][:2]
                    elbow_pos = kps[R_ELBOW][:2]
                else:
                    wrist, elbow, shoulder = kps[L_WRIST][:2], kps[L_ELBOW][:2], kps[L_SHOULDER][:2]
                    elbow_pos = kps[L_ELBOW][:2]
                angle = calculate_angle(wrist, elbow, shoulder)
                if angle > 160:
                    stage = 'up'
                if angle < 100 and stage == 'up':
                    stage = 'down'
                    counter += 1
                    print(f"Pushup #{counter}")

                # Draw keypoints
                for idx, kp in enumerate(kps):
                    x, y, conf = int(kp[0]), int(kp[1]), kp[2]
                    if conf > 0.3:
                        cv2.circle(frame, (x, y), 5, (0, 255, 0), -1)
                        cv2.putText(frame, KP_NAMES[idx], (x-10, y-10),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1)

                # Draw angle
                ex, ey = int(elbow_pos[0]), int(elbow_pos[1])
                cv2.putText(frame, f"{int(angle)}", (ex, ey),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)

        # Draw counter
        cv2.rectangle(frame, (0, 0), (200, 60), (0, 0, 0), -1)
        cv2.putText(frame, f"Pushups: {counter}", (10, 35),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

        current_frame = frame.copy()

    if cap:
        cap.release()
        cap = None
        current_frame = None

def generate_frames():
    global current_frame
    while True:
        if current_frame is not None:
            _, buffer = cv2.imencode('.jpg', current_frame)
            frame_bytes = buffer.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

@app.route('/video')
def video_feed():
    return Response(generate_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/start', methods=['POST'])
def start_session():
    global counter, stage, session_active, detection_thread
    if session_active:
        return jsonify({'status': 'already running'})
    counter = 0
    stage = None
    session_active = True
    detection_thread = threading.Thread(target=detection_loop, daemon=True)
    detection_thread.start()
    return jsonify({'status': 'started'})

@app.route('/count', methods=['GET'])
def get_count():
    return jsonify({'count': counter, 'stage': stage})

@app.route('/stop', methods=['POST'])
def stop_session():
    global session_active
    session_active = False
    return jsonify({'status': 'stopped', 'total': counter})

if __name__ == '__main__':
    app.run(port=5000)