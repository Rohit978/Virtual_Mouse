import os
import sys
import time
import json
import threading
import ctypes
import math
from collections import deque

import cv2
import numpy as np
import mediapipe as mp
import pyautogui
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QVBoxLayout,
    QHBoxLayout, QSlider, QSpinBox, QCheckBox, QMessageBox, QLabel as QLab
)
from snake_game import SnakeGame

CONFIG_PATH = "config.json"
DEFAULT_CFG = {
    "smoothing_min": 0.12,
    "smoothing_beta": 0.007,
    "sensitivity": 1.1,
    "camera_index": 0,
    "click_distance_norm": 0.06,
    "use_raw_move": True,
    "median_window": 5,
    "pinch_confirm_frames": 4,
    "gesture_confirm_frames": 3,
    "deadzone_min_px": 2
}

if os.path.exists(CONFIG_PATH):
    try:
        cfg = json.load(open(CONFIG_PATH, "r"))
    except Exception:
        cfg = DEFAULT_CFG.copy()
else:
    cfg = DEFAULT_CFG.copy()

pyautogui.FAILSAFE = False
screen_w, screen_h = pyautogui.size()

def set_cursor_pos(x: int, y: int):
    try:
        ctypes.windll.user32.SetCursorPos(int(x), int(y))
    except Exception:
        try:
            pyautogui.moveTo(x, y, duration=0)
        except Exception:
            pass

def exponential_smoothing(alpha, x, x_prev):
    return alpha * x + (1 - alpha) * x_prev

class OneEuroFilter:
    def __init__(self, freq=120.0, min_cutoff=0.12, beta=0.007, d_cutoff=1.0):
        self.freq = float(freq)
        self.min_cutoff = float(min_cutoff)
        self.beta = float(beta)
        self.d_cutoff = float(d_cutoff)
        self.x_prev = None
        self.dx_prev = 0.0
        self.last_time = None

    def alpha(self, cutoff, dt):
        tau = 1.0 / (2 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def filter(self, x, timestamp=None):
        now = time.time() if timestamp is None else timestamp
        if self.last_time is None:
            dt = 1.0 / self.freq
        else:
            dt = max(1e-6, now - self.last_time)
        self.last_time = now

        if self.x_prev is None:
            self.x_prev = x
            self.dx_prev = 0.0
            return x

        dx = (x - self.x_prev) / dt
        a_d = self.alpha(self.d_cutoff, dt)
        dx_hat = exponential_smoothing(a_d, dx, self.dx_prev)

        cutoff = self.min_cutoff + self.beta * abs(dx_hat)

        a = self.alpha(cutoff, dt)
        x_hat = exponential_smoothing(a, x, self.x_prev)

        self.x_prev = x_hat
        self.dx_prev = dx_hat
        return x_hat

mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils

def hand_bbox(lm_list):
    xs = [p[0] for p in lm_list]
    ys = [p[1] for p in lm_list]
    x1, x2 = min(xs), max(xs)
    y1, y2 = min(ys), max(ys)
    return x1, y1, x2, y2

def normalized_distance(a, b, bbox_w):
    return math.hypot(a[0]-b[0], a[1]-b[1]) / max(1.0, bbox_w)

def angle_between(a, b, c):
    ab = (a[0]-b[0], a[1]-b[1])
    cb = (c[0]-b[0], c[1]-b[1])
    dot = ab[0]*cb[0] + ab[1]*cb[1]
    mag = math.hypot(*ab) * math.hypot(*cb)
    if mag == 0:
        return 0.0
    cos_v = max(-1.0, min(1.0, dot / mag))
    return math.degrees(math.acos(cos_v))

def compute_fingers_up(lm_list):
    res = [0]*5
    try:
        tips = [4, 8, 12, 16, 20]
        pips = [3, 6, 10, 14, 18]
        thumb_tip = lm_list[4]
        thumb_ip = lm_list[3]
        thumb_mcp = lm_list[2]
        wrist = lm_list[0]
        res[0] = 1 if abs(thumb_tip[0] - thumb_mcp[0]) > 6 and (abs(thumb_tip[0]-wrist[0]) > abs(thumb_ip[0]-wrist[0])) else 0

        for i in range(1,5):
            tip = lm_list[tips[i]]
            pip = lm_list[pips[i-1]]
            mcp = lm_list[pips[i-1]-1]
            cond1 = tip[1] < pip[1] - 3
            ang = angle_between(lm_list[pips[i-1]-2] if (pips[i-1]-2)>=0 else mcp, pip, tip)
            cond2 = ang < 60
            res[i] = 1 if cond1 and cond2 else 0
    except Exception:
        return [0,0,0,0,0]
    return res

def local_map_gesture_to_action(gesture_label: str):
    if gesture_label == "pinch":
        return {"action":"left_click"}
    if gesture_label == "two_fingers":
        return {"action":"right_click"}
    if gesture_label == "three_fingers":
        return {"action":"screenshot"}
    return {"action":"none"}

class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Gaming Virtual Mouse (Stable & Accurate)")
        self.resize(1000, 760)

        self.video_label = QLabel()
        self.video_label.setFixedSize(960, 540)
        self.video_label.setStyleSheet("background: black;")

        self.smooth_min_slider = QSlider(Qt.Horizontal)
        self.smooth_min_slider.setRange(1, 200)
        self.smooth_min_slider.setValue(int(cfg.get("smoothing_min", 0.12) * 1000))

        self.smooth_beta_slider = QSlider(Qt.Horizontal)
        self.smooth_beta_slider.setRange(0, 50)
        self.smooth_beta_slider.setValue(int(cfg.get("smoothing_beta", 0.007) * 1000))

        self.sens_slider = QSlider(Qt.Horizontal)
        self.sens_slider.setRange(50, 300)
        self.sens_slider.setValue(int(cfg.get("sensitivity", 1.1) * 100))

        self.click_spin = QSpinBox()
        self.click_spin.setRange(2, 200)
        self.click_spin.setValue(int(cfg.get("click_distance_norm", 0.06) * 1000))

        self.raw_move_checkbox = QCheckBox("Raw Move (SetCursorPos)")
        self.raw_move_checkbox.setChecked(cfg.get("use_raw_move", True))

        self.cam_selector = QSpinBox()
        self.cam_selector.setRange(0, 10)
        self.cam_selector.setValue(cfg.get("camera_index", 0))

        self.start_btn = QPushButton("Start")
        self.start_btn.clicked.connect(self.start_cam)
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.clicked.connect(self.stop_cam)
        self.save_btn = QPushButton("Save Settings")
        self.save_btn.clicked.connect(self.save_settings)
        self.snake_btn = QPushButton("Play Snake Game")
        self.snake_btn.clicked.connect(self.toggle_snake_game)

        v = QVBoxLayout()
        v.addWidget(self.video_label)

        controls = QHBoxLayout()
        controls.addWidget(QLab("Smoothing min"))
        controls.addWidget(self.smooth_min_slider)
        controls.addWidget(QLab("Smoothing beta"))
        controls.addWidget(self.smooth_beta_slider)
        controls.addWidget(QLab("Sensitivity"))
        controls.addWidget(self.sens_slider)
        controls.addWidget(QLab("ClickNorm x1000"))
        controls.addWidget(self.click_spin)
        controls.addWidget(QLab("Camera"))
        controls.addWidget(self.cam_selector)
        controls.addWidget(self.raw_move_checkbox)
        controls.addWidget(self.start_btn)
        controls.addWidget(self.stop_btn)
        controls.addWidget(self.save_btn)
        controls.addWidget(self.snake_btn)
        v.addLayout(controls)
        self.setLayout(v)

        self.cap = None
        self.detector = None
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_frame)

        self.filter_x = OneEuroFilter(min_cutoff=cfg.get("smoothing_min",0.12), beta=cfg.get("smoothing_beta",0.007))
        self.filter_y = OneEuroFilter(min_cutoff=cfg.get("smoothing_min",0.12), beta=cfg.get("smoothing_beta",0.007))
        self.median_window = cfg.get("median_window", 5)
        self.pos_history = deque(maxlen=self.median_window)

        self.gesture_counters = {}
        self.pinch_frames = 0
        self.pinch_last_time = 0.0

        self.click_cooldown = 0.0
        self.screenshot_cooldown = 0.0

        self.running = False
        self.snake_game = None
        self.snake_game_active = False
        self.last_hand_pos_norm = (0.5, 0.5)

    def start_cam(self):
        cam_idx = int(self.cam_selector.value())
        cfg["camera_index"] = cam_idx
        if self.cap:
            self.cap.release()
            self.cap = None
        self.cap = cv2.VideoCapture(cam_idx, cv2.CAP_DSHOW if os.name=='nt' else 0)
        if not self.cap.isOpened():
            QMessageBox.critical(self, "Camera Error", f"Cannot open camera index {cam_idx}")
            return
        self.detector = mp_hands.Hands(max_num_hands=1, min_detection_confidence=0.7, min_tracking_confidence=0.6)
        self.timer.start(8)
        self.running = True

    def stop_cam(self):
        self.timer.stop()
        self.running = False
        if self.cap:
            self.cap.release()
            self.cap = None
        if self.detector:
            self.detector.close()
            self.detector = None
    
    def toggle_snake_game(self):
        if self.snake_game is None or not self.snake_game.isVisible():
            if self.snake_game is None:
                self.snake_game = SnakeGame()
            self.snake_game.show()
            self.snake_game.start_game()
            self.snake_game_active = True
            self.snake_btn.setText("Close Snake Game")
            if self.running and hasattr(self.snake_game, 'control_hint'):
                self.snake_game.control_hint.setText("✓ Camera active - Move hand or use Arrow Keys/WASD")
                self.snake_game.control_hint.setStyleSheet("""
                    color: #00ff88;
                    font-size: 11px;
                    background: transparent;
                    padding: 3px;
                """)
            elif hasattr(self.snake_game, 'control_hint'):
                self.snake_game.control_hint.setText("⚠️ Start camera for hand control (Or use Arrow Keys/WASD)")
                self.snake_game.control_hint.setStyleSheet("""
                    color: #ffaa00;
                    font-size: 11px;
                    background: transparent;
                    padding: 3px;
                """)
        else:
            self.snake_game.stop_game()
            self.snake_game.close()
            self.snake_game_active = False
            self.snake_btn.setText("Play Snake Game")

    def save_settings(self):
        cfg["smoothing_min"] = self.smooth_min_slider.value() / 1000.0
        cfg["smoothing_beta"] = self.smooth_beta_slider.value() / 1000.0
        cfg["sensitivity"] = self.sens_slider.value() / 100.0
        cfg["click_distance_norm"] = self.click_spin.value() / 1000.0
        cfg["use_raw_move"] = self.raw_move_checkbox.isChecked()
        cfg["camera_index"] = int(self.cam_selector.value())
        with open(CONFIG_PATH, "w") as f:
            json.dump(cfg, f, indent=2)
        QMessageBox.information(self, "Saved", "Settings saved to config.json")

    def update_frame(self):
        if not self.cap or not self.running:
            return
        ok, frame = self.cap.read()
        if not ok or frame is None:
            return
        frame = cv2.flip(frame, 1)
        fh, fw = frame.shape[:2]

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        res = self.detector.process(rgb)
        lm_list = []
        if res.multi_hand_landmarks:
            hand = res.multi_hand_landmarks[0]
            for i, lm in enumerate(hand.landmark):
                lm_list.append((int(lm.x * fw), int(lm.y * fh)))
            mp_draw.draw_landmarks(frame, hand, mp_hands.HAND_CONNECTIONS)

        if lm_list:
            self.handle_movement_and_gestures(lm_list, frame)
        elif self.snake_game_active and self.snake_game and self.snake_game.isVisible():
            pass

        img = QImage(frame.data, fw, fh, QImage.Format_BGR888)
        pix = QPixmap.fromImage(img).scaled(self.video_label.width(), self.video_label.height(), Qt.KeepAspectRatio)
        self.video_label.setPixmap(pix)

    def handle_movement_and_gestures(self, lm_list, frame):
        ix, iy = lm_list[8]
        fh, fw = frame.shape[:2]

        x1, y1, x2, y2 = hand_bbox(lm_list)
        bbox_w = max(1.0, x2 - x1)
        bbox_h = max(1.0, y2 - y1)

        nx = (ix - 0) / fw
        ny = (iy - 0) / fh
        nx = max(0.0, min(1.0, nx))
        ny = max(0.0, min(1.0, ny))

        self.last_hand_pos_norm = (nx, ny)

        screen_x = nx * screen_w
        screen_y = ny * screen_h

        self.pos_history.append((screen_x, screen_y))
        median_x = np.median([p[0] for p in self.pos_history])
        median_y = np.median([p[1] for p in self.pos_history])

        self.filter_x.min_cutoff = self.smooth_min_slider.value() / 1000.0
        self.filter_x.beta = self.smooth_beta_slider.value() / 1000.0
        self.filter_y.min_cutoff = self.filter_x.min_cutoff
        self.filter_y.beta = self.filter_x.beta

        fx = self.filter_x.filter(median_x)
        fy = self.filter_y.filter(median_y)

        hand_size = bbox_w
        deadzone = max(cfg.get("deadzone_min_px", 2), int(hand_size * 0.01))
        if abs(fx - getattr(self, 'last_x', fx)) < deadzone and abs(fy - getattr(self, 'last_y', fy)) < deadzone:
            fx = getattr(self, 'last_x', fx)
            fy = getattr(self, 'last_y', fy)

        self.last_x, self.last_y = fx, fy

        sens = self.sens_slider.value() / 100.0
        center_x, center_y = screen_w/2.0, screen_h/2.0
        adj_x = center_x + (fx - center_x) * sens
        adj_y = center_y + (fy - center_y) * sens

        if self.snake_game_active and self.snake_game and self.snake_game.isVisible():
            self.snake_game.handle_hand_direction(nx, ny)
        else:
            if self.raw_move_checkbox.isChecked() or cfg.get("use_raw_move", True):
                set_cursor_pos(int(adj_x), int(adj_y))
            else:
                try:
                    pyautogui.moveTo(adj_x, adj_y, duration=0)
                except Exception:
                    pass

        fingers = compute_fingers_up(lm_list)
        gesture_label = self.determine_local_gesture(fingers, lm_list, bbox_w)

        action_obj = local_map_gesture_to_action(gesture_label)
        self.execute_action(action_obj, fingers, lm_list, gesture_label)

    def determine_local_gesture(self, fingers, lm_list, bbox_w):
        thumb_tip = lm_list[4]
        idx_tip = lm_list[8]
        pinch_norm = normalized_distance(thumb_tip, idx_tip, bbox_w)
        pinch_thresh = cfg.get("click_distance_norm", 0.06)

        ang = angle_between(lm_list[3], lm_list[4], lm_list[8])
        idx_angle = angle_between(lm_list[6], lm_list[8], lm_list[5])

        candidate = "unknown"
        if pinch_norm < pinch_thresh and ang < 70:
            candidate = "pinch"
        elif fingers == [0,1,1,0,0]:
            candidate = "two_fingers"
        elif sum(fingers) == 3:
            candidate = "three_fingers"
        elif sum(fingers) == 5:
            candidate = "palm"
        elif fingers == [0,1,0,0,0]:
            candidate = "index_only"
        else:
            candidate = "unknown"

        need = cfg.get("gesture_confirm_frames", 3)
        prev = self.gesture_counters.get("current", {"label": None, "count": 0})
        if prev["label"] == candidate:
            prev["count"] += 1
        else:
            prev["label"] = candidate
            prev["count"] = 1
        self.gesture_counters["current"] = prev

        if prev["count"] >= need:
            return candidate
        else:
            return "none"

    def execute_action(self, action_obj, fingers, lm_list, gesture_label):
        if not action_obj:
            return
        act = action_obj.get("action", "none")
        now = time.time()

        if gesture_label == "pinch":
            thumb_x, thumb_y = lm_list[4]
            idx_x, idx_y = lm_list[8]
            bbox_w = max(1.0, hand_bbox(lm_list)[2] - hand_bbox(lm_list)[0])
            dist_norm = normalized_distance((thumb_x, thumb_y), (idx_x, idx_y), bbox_w)
            if dist_norm < cfg.get("click_distance_norm", 0.06):
                self.pinch_frames += 1
            else:
                self.pinch_frames = 0
            if self.pinch_frames >= cfg.get("pinch_confirm_frames", 4) and now - self.click_cooldown > 0.12:
                if self.snake_game_active and self.snake_game and self.snake_game.isVisible():
                    self.snake_game.toggle_pause()
                    self.click_cooldown = now
                elif act == "left_click" or act == "none":
                    pyautogui.mouseDown()
                    pyautogui.mouseUp()
                    self.click_cooldown = now
                self.pinch_frames = 0
            return

        if act == "left_click":
            if now - self.click_cooldown > 0.15:
                pyautogui.mouseDown()
                pyautogui.mouseUp()
                self.click_cooldown = now
        elif act == "right_click":
            if now - self.click_cooldown > 0.2:
                if self.snake_game_active and self.snake_game and self.snake_game.isVisible():
                    self.snake_game.restart()
                else:
                    pyautogui.rightClick()
                self.click_cooldown = now
        elif act == "screenshot":
            if now - self.screenshot_cooldown > 1.0:
                pyautogui.screenshot("handshot.png")
                self.screenshot_cooldown = now
        elif act == "macro":
            params = action_obj.get("params", {})
            name = params.get("name", "")
            on_gesture(name, fingers, lm_list)
        elif act == "none":
            on_gesture(gesture_label, fingers, lm_list)
        else:
            on_gesture(act, fingers, lm_list)

    def fingers_up(self, lm):
        return compute_fingers_up(lm)

def on_gesture(gesture, fingers, lm_list):
    try:
        if gesture == "index_only":
            pyautogui.press('f')
        elif gesture == "palm":
            pyautogui.keyDown('shift'); time.sleep(0.05); pyautogui.keyUp('shift')
        elif gesture == "burst_fire":
            for _ in range(3):
                pyautogui.mouseDown(); pyautogui.mouseUp(); time.sleep(0.03)
    except Exception:
        pass

def main():
    app = QApplication(sys.argv)
    w = MainWindow()

    for i in range(6):
        cap = cv2.VideoCapture(i, cv2.CAP_DSHOW if os.name=='nt' else 0)
        if cap.isOpened():
            w.cam_selector.setValue(i)
            cap.release()
    w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
