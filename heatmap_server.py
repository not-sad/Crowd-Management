import cv2
import numpy as np
import time
from flask import Flask, Response, render_template_string
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

# ── Your exact heatmap logic, wrapped into a frame generator ──

def generate_frames():
    img = cv2.imread('map.jpg')
    if img is None:
        img = np.ones((600, 1000, 3), dtype=np.uint8) * 30  # dark fallback
    else:
        img = cv2.resize(img, (1000, 600))

    green_matrix = np.zeros((img.shape[0], img.shape[1]), dtype=np.float32)
    red_matrix   = np.zeros((img.shape[0], img.shape[1]), dtype=np.float32)

    start_time = time.time()

    # --- YOUR ZONE COORDINATES (same as your .py file) ---
    green_zones = [(200, 150), (350, 100)]
    red_zones   = [(500, 250), (200, 450), (850, 400)]

    while True:
        elapsed = time.time() - start_time

        if elapsed > 2.0:
            pulse = (np.sin(time.time() * 4) + 1) / 2

            # Reset matrices each frame so pulse works correctly
            green_matrix[:] = 0
            red_matrix[:] = 0

            for pos in green_zones:
                cv2.circle(green_matrix, pos, 60, pulse, -1)
            for pos in red_zones:
                cv2.circle(red_matrix, pos, 60, pulse, -1)

        g_blur = cv2.GaussianBlur(green_matrix, (95, 95), 0)
        r_blur = cv2.GaussianBlur(red_matrix,   (95, 95), 0)

        overlay = img.copy()
        overlay[g_blur > 0.05] = [0, 180, 80]   # green
        overlay[r_blur > 0.05] = [30, 30, 200]  # red

        result = cv2.addWeighted(img, 0.45, overlay, 0.55, 0)

        # Encode as JPEG and yield as MJPEG stream
        _, buffer = cv2.imencode('.jpg', result, [cv2.IMWRITE_JPEG_QUALITY, 85])
        frame = buffer.tobytes()

        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')

        time.sleep(0.033)  # ~30fps


# ── Heatmap viewer page (opened by the button) ──
HEATMAP_PAGE = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>CrowdGuard – Live Heatmap</title>
  <link href="https://fonts.googleapis.com/css2?family=Orbitron:wght@500;700&family=Poppins:wght@400;500&display=swap" rel="stylesheet">
  <style>
    * { margin: 0; box-sizing: border-box; }

    body {
      background: #060f0b;
      color: white;
      font-family: 'Poppins', sans-serif;
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      align-items: center;
    }

    /* Top bar */
    .topbar {
      width: 100%;
      background: #0a0a0a;
      padding: 14px 40px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      border-bottom: 1px solid #1a3d2a;
    }

    .logo {
      font-family: 'Orbitron', sans-serif;
      font-size: 20px;
      background: linear-gradient(90deg, #b8f2e6, #9effc5);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      letter-spacing: 2px;
    }

    .back-btn {
      text-decoration: none;
      color: #9effc5;
      font-size: 14px;
      border: 1px solid #2a5c42;
      padding: 7px 18px;
      border-radius: 8px;
      transition: all 0.2s;
    }
    .back-btn:hover { background: #1a3d2a; }

    /* Main content */
    .content {
      padding: 40px 20px;
      width: 100%;
      max-width: 1100px;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 24px;
    }

    h1 {
      font-family: 'Orbitron', sans-serif;
      font-size: 22px;
      color: #00ffc3;
      letter-spacing: 3px;
      text-align: center;
    }

    /* Pulsing live badge */
    .live-badge {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 13px;
      color: #ff5555;
      font-weight: 500;
    }

    .live-dot {
      width: 10px; height: 10px;
      background: #ff4444;
      border-radius: 50%;
      animation: blink 1s infinite;
    }

    @keyframes blink {
      0%, 100% { opacity: 1; box-shadow: 0 0 6px #ff4444; }
      50%       { opacity: 0.3; box-shadow: none; }
    }

    /* Stream container */
    .stream-box {
      width: 100%;
      border-radius: 14px;
      overflow: hidden;
      border: 1px solid #1e4d38;
      box-shadow: 0 0 50px rgba(0,255,150,0.07);
      position: relative;
    }

    .stream-box img {
      width: 100%;
      display: block;
    }

    /* Overlay title on stream */
    .stream-label {
      position: absolute;
      top: 14px;
      left: 50%;
      transform: translateX(-50%);
      font-family: 'Orbitron', sans-serif;
      font-size: 15px;
      color: rgba(255,255,255,0.7);
      letter-spacing: 2px;
      pointer-events: none;
    }

    /* Legend */
    .legend {
      display: flex;
      gap: 32px;
      flex-wrap: wrap;
      justify-content: center;
    }

    .legend-item {
      display: flex;
      align-items: center;
      gap: 10px;
      font-size: 14px;
      color: #aaa;
    }

    .dot {
      width: 16px; height: 16px;
      border-radius: 50%;
    }

    .dot-safe   { background: rgba(0,180,80,0.9);  box-shadow: 0 0 8px rgba(0,200,80,0.6); }
    .dot-danger { background: rgba(200,40,40,0.9); box-shadow: 0 0 8px rgba(220,50,50,0.6); }

    /* Alert banner */
    .alert {
      width: 100%;
      max-width: 700px;
      background: rgba(220,50,50,0.12);
      border: 1px solid rgba(220,50,50,0.4);
      border-radius: 10px;
      padding: 14px 24px;
      text-align: center;
      color: #ff7070;
      font-size: 14px;
      animation: glow 2s infinite;
    }

    @keyframes glow {
      0%, 100% { box-shadow: 0 0 0 rgba(220,50,50,0.2); }
      50%       { box-shadow: 0 0 20px rgba(220,50,50,0.35); }
    }
  </style>
</head>
<body>

  <div class="topbar">
    <div class="logo">🛡 CrowdGuard</div>
    <div class="live-badge"><div class="live-dot"></div> LIVE FEED</div>
    <a class="back-btn" href="javascript:window.close()">✕ Close</a>
  </div>

  <div class="content">
    <h1>STADIUM ZONE HEATMAP</h1>

    <div class="legend">
      <div class="legend-item"><div class="dot dot-safe"></div> Safe Zone</div>
      <div class="legend-item"><div class="dot dot-danger"></div> Danger Zone</div>
    </div>

    <div class="stream-box">
      <div class="stream-label">AUTOMATED_STADIUM_DEMO</div>
      <img src="/video_feed" alt="Live heatmap stream">
    </div>

    <div class="alert">
      🚨 <strong>ALERT:</strong> Danger zones detected at Block C, South Gate, East Exit — Security teams notified
    </div>
  </div>

</body>
</html>
"""

@app.route('/')
def heatmap_page():
    return render_template_string(HEATMAP_PAGE)

@app.route('/video_feed')
def video_feed():
    return Response(
        generate_frames(),
        mimetype='multipart/x-mixed-replace; boundary=frame'
    )

if __name__ == '__main__':
    print("🛡  CrowdGuard heatmap server running at http://localhost:5001")
    app.run(host='0.0.0.0', port=5001, threaded=True)
