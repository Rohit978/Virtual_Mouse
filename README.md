#  Virtual Mouse - Hand Gesture Control

Control your computer mouse using hand gestures! This project uses your webcam and MediaPipe hand tracking to transform your hand movements into precise cursor control and gestures into mouse clicks.

##  Features

- **Precise Cursor Control**: Use your index finger to move the mouse cursor with smooth, accurate tracking
- **Gesture Recognition**: Multiple hand gestures for different actions:
  - **Pinch** (thumb + index) → Left Click
  - **Two Fingers** (index + middle) → Right Click
  - **Three Fingers** → Screenshot
  - **Index Only** → Press 'F' key (customizable)
  - **Palm** (all fingers) → Press Shift key (customizable)
- **Snake Game**: Built-in hand-controlled snake game! Control the snake by moving your hand in different directions
- **Advanced Smoothing**: OneEuro filter algorithm for jitter-free, natural cursor movement
- **Real-time Video Feed**: See your hand tracking in real-time with hand landmarks visualization
- **Customizable Settings**: Adjust sensitivity, smoothing, click thresholds, and more
- **Gaming Optimized**: Low-latency cursor movement using native Windows API for responsive control

##  Quick Start

### Prerequisites

- Python 3.7 or higher
- A webcam connected to your computer
- Windows, macOS, or Linux

### Installation

1. **Clone or download this repository**

2. **Install dependencies**:
   ```bash
   pip install opencv-python mediapipe pyautogui numpy pillow PySide6
   ```

   Or if you have a `requirements.txt`:
   ```bash
   pip install -r requirements.txt
   pip install PySide6
   ```

3. **Run the application**:
   ```bash
   python main.py
   ```

##  How to Use

1. **Launch the application** - The main window will open with a video preview area and control sliders

2. **Select your camera** - Use the camera selector (0-10) to choose the correct webcam if you have multiple cameras

3. **Click "Start"** - Your webcam will activate and start tracking your hand

4. **Position yourself** - Make sure your hand is visible in the camera frame

5. **Control the mouse**:
   - **Move cursor**: Point your index finger and move your hand around
   - **Left click**: Pinch your thumb and index finger together
   - **Right click**: Hold up your index and middle fingers
   - **Screenshot**: Hold up three fingers
   - **Custom actions**: Index only or palm gestures trigger customizable keyboard actions

6. **Play Snake Game** (optional):
   - Click "Play Snake Game" button to launch the hand-controlled snake game
   - Move your hand in different directions to control the snake
   - Pinch to pause/unpause
   - Two fingers to restart after game over

7. **Adjust settings** - Use the sliders to fine-tune sensitivity and smoothing to your preference

8. **Save settings** - Click "Save Settings" to save your preferences to `config.json`

9. **Stop tracking** - Click "Stop" when you're done

##  Settings Explained

### Smoothing Min
Controls the minimum cutoff frequency for the smoothing filter. Lower values = more smoothing (less jitter, but slightly more lag). Default: 0.12

### Smoothing Beta
Controls how aggressively the filter adapts to fast movements. Higher values = more responsive to quick movements. Default: 0.007

### Sensitivity
Overall cursor movement sensitivity. Higher values = cursor moves further for the same hand movement. Range: 0.5x to 3.0x. Default: 1.1x

### ClickNorm x1000
Normalized pinch distance threshold (multiplied by 1000 for display). Lower values = need to pinch closer together to trigger click. Default: 60 (0.06 normalized)

### Raw Move (SetCursorPos)
Uses native Windows API for cursor movement (faster, recommended for gaming). Uncheck to use PyAutoGUI instead.

### Camera
Select which camera device to use (0-10). The app will auto-detect available cameras on startup.

##  Gesture Guide

### Mouse Control Gestures

| Gesture | Description | Action |
|---------|-------------|--------|
| **Point** | Index finger extended, others closed | Move cursor |
| **Pinch** | Thumb and index finger touching | Left click (or pause/unpause in Snake game) |
| **Two Fingers** | Index and middle fingers up | Right click (or restart in Snake game) |
| **Three Fingers** | Index, middle, and ring fingers up | Screenshot |
| **Index Only** | Only index finger extended | Press 'F' key |
| **Palm** | All five fingers extended | Press Shift key |

### Snake Game Controls

When the Snake game is active:
- **Move Hand**: Control snake direction by moving your hand relative to the center of the camera frame
  - Hand to the right → Snake moves right
  - Hand to the left → Snake moves left
  - Hand up → Snake moves up
  - Hand down → Snake moves down
- **Pinch**: Pause/unpause the game
- **Two Fingers**: Restart the game after game over

## 🔧 Customization

### Custom Gesture Actions

You can customize what happens when certain gestures are detected by editing the `on_gesture()` function in `main.py`:

```python
def on_gesture(gesture, fingers, lm_list):
    try:
        if gesture == "index_only":
            pyautogui.press('f')  # Change 'f' to any key
        elif gesture == "palm":
            pyautogui.keyDown('shift')
            time.sleep(0.05)
            pyautogui.keyUp('shift')
        elif gesture == "burst_fire":
            for _ in range(3):
                pyautogui.mouseDown()
                pyautogui.mouseUp()
                time.sleep(0.03)
    except Exception:
        pass
```

### Configuration File

Settings are automatically saved to `config.json`. You can manually edit this file to adjust advanced settings:

```json
{
  "smoothing_min": 0.12,
  "smoothing_beta": 0.007,
  "sensitivity": 1.1,
  "camera_index": 0,
  "click_distance_norm": 0.06,
  "use_raw_move": true,
  "median_window": 5,
  "pinch_confirm_frames": 4,
  "gesture_confirm_frames": 3,
  "deadzone_min_px": 2
}
```

## 🐛 Troubleshooting

### Camera not working
- Make sure no other application is using your webcam
- Try different camera indices (0, 1, 2, etc.)
- Check that your camera drivers are installed

### Cursor movement is jittery
- Increase "Smoothing Min" value
- Increase "Smoothing Beta" value
- Make sure you have good lighting
- Keep your hand steady and visible

### Cursor movement is too slow/fast
- Adjust the "Sensitivity" slider
- Move your hand closer to or further from the camera

### Clicks not registering
- Decrease "ClickNorm x1000" value (make pinch threshold smaller)
- Make sure you're pinching thumb and index finger close together
- Check that your hand is fully visible in the camera frame

### Application crashes
- Make sure all dependencies are installed correctly
- Check that your Python version is 3.7 or higher
- Try running from command line to see error messages

##  Tips for Best Performance

1. **Lighting**: Ensure good, even lighting on your hand
2. **Background**: Use a contrasting background (avoid skin-colored backgrounds)
3. **Distance**: Keep your hand 1-3 feet from the camera
4. **Stability**: Keep your hand steady for more accurate tracking
5. **Calibration**: Adjust sensitivity and smoothing to match your movement style
6. **Gaming**: Enable "Raw Move" for lowest latency

##  Project Structure

```
virtual_mouse_project/
├── main.py              # Main application code
├── snake_game.py        # Snake game implementation
├── config.json          # Saved settings (auto-generated)
├── requirements.txt     # Python dependencies
├── README.md           # This file
└── handshot.png         # Screenshots saved here
```

##  Technical Details

- **Hand Tracking**: MediaPipe Hands solution
- **Smoothing Algorithm**: OneEuro filter (adaptive low-pass filter)
- **Cursor Control**: Native Windows API (`SetCursorPos`) or PyAutoGUI
- **UI Framework**: PySide6 (Qt for Python)
- **Video Processing**: OpenCV

##  License

This project is open source and available for personal and educational use.

##  Contributing

Feel free to fork this project and submit pull requests with improvements!

##  Disclaimer

This software is provided as-is. Use at your own risk. Make sure to test thoroughly before using in critical applications.

---

**Enjoy controlling your computer with hand gestures!** 

