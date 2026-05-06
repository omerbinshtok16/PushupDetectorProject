from flask import Flask, jsonify, Response
import cv2
import numpy as np
import threading
import time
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
last_error = None

KP_NAMES = ['R_Hip', 'R_Shoulder', 'R_Elbow', 'L_Shoulder', 'L_Hip', 'L_Elbow', 'L_Wrist', 'R_Wrist']
R_WRIST, R_ELBOW, R_SHOULDER = 7, 2, 1
L_WRIST, L_ELBOW, L_SHOULDER = 6, 5, 3

def warmup_model():
    try:
        dummy = np.zeros((256, 256, 3), dtype=np.uint8)
        model(dummy, conf=0.5, verbose=False)
        print("Model warmup complete.")
    except Exception as e:
        print(f"Model warmup failed: {e}")

def calculate_angle(a, b, c):
    a, b, c = np.array(a), np.array(b), np.array(c)
    radians = np.arctan2(c[1]-b[1], c[0]-b[0]) - np.arctan2(a[1]-b[1], a[0]-b[0])
    angle = np.abs(np.degrees(radians))
    if angle > 180:
        angle = 360 - angle
    return angle

def detection_loop():
    global counter, stage, cap, session_active, current_frame, last_error
    last_error = None
    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    if not cap.isOpened():
        cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    frame_index = 0
    try:
        if not cap.isOpened():
            raise RuntimeError("Could not open camera device 0.")

        # Allow camera driver to warm up and ensure at least one frame arrives.
        got_first_frame = False
        for _ in range(50):
            ret, frame = cap.read()
            if ret:
                current_frame = frame.copy()
                got_first_frame = True
                break
            time.sleep(0.05)
        if not got_first_frame:
            raise RuntimeError("Camera opened but no frames were received.")

        while session_active:
            ret, frame = cap.read()
            if not ret:
                continue
            # Publish camera frame immediately so preview appears fast.
            current_frame = frame.copy()
            frame_index += 1

            # Run heavy detection every 2nd frame to reduce startup lag/CPU.
            if frame_index % 2 != 0:
                continue

            inference_frame = cv2.resize(frame, (640, 480))
            results = model(inference_frame, conf=0.5, verbose=False)
            for result in results:
                if result.keypoints is None:
                    continue
                for person in result.keypoints.data:
                    kps = person.cpu().numpy()
                    if len(kps) <= max(R_WRIST, R_ELBOW, R_SHOULDER, L_WRIST, L_ELBOW, L_SHOULDER):
                        continue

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
                            label = KP_NAMES[idx] if idx < len(KP_NAMES) else f"kp{idx}"
                            cv2.putText(frame, label, (x-10, y-10),
                                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1)

                    # Draw angle
                    ex, ey = int(elbow_pos[0]), int(elbow_pos[1])
                    cv2.putText(frame, f"{int(angle)}", (ex, ey),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)

            current_frame = frame.copy()
    except Exception as e:
        last_error = str(e)
        session_active = False
        print(f"Detection loop crashed: {last_error}")
    finally:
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

@app.route('/frame', methods=['GET'])
def frame_snapshot():
    if current_frame is None:
        return jsonify({'error': 'no frame available'}), 503
    ok, buffer = cv2.imencode('.jpg', current_frame)
    if not ok:
        return jsonify({'error': 'encode failed'}), 500
    return Response(buffer.tobytes(), mimetype='image/jpeg')

@app.route('/start', methods=['GET', 'POST'])
def start_session():
    global counter, stage, session_active, detection_thread, last_error
    if session_active:
        return jsonify({'status': 'already running'})
    counter = 0
    stage = None
    last_error = None
    session_active = True
    detection_thread = threading.Thread(target=detection_loop, daemon=True)
    detection_thread.start()
    return jsonify({'status': 'started'})

@app.route('/count', methods=['GET'])
def get_count():
    return jsonify({
        'count': counter,
        'stage': stage,
        'session_active': session_active,
        'has_frame': current_frame is not None,
        'error': last_error
    })

@app.route('/stop', methods=['GET', 'POST'])
def stop_session():
    global session_active
    session_active = False
    return jsonify({'status': 'stopped', 'total': counter})

if __name__ == '__main__':
    warmup_model()
    app.run(port=5000)