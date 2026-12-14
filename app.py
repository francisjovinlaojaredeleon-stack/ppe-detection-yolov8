"""PPE Detection web app (Flask + YOLOv8).

Run:  python app.py   then open http://localhost:5000
Put your trained weights next to this file as best.pt
(or set the PPE_MODEL environment variable to another path).
"""
import base64
import os
import time
from pathlib import Path

import cv2
import numpy as np
from flask import Flask, jsonify, render_template, request

BASE = Path(__file__).parent
MODEL_PATH = os.environ.get("PPE_MODEL", str(BASE / "best.pt"))

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 MB uploads

# Different datasets spell class names differently, so accept a few aliases.
ALIASES = {
    "person": {"person", "worker"},
    "helmet": {"helmet", "hardhat", "hard hat", "hard-hat"},
    "vest": {"vest", "safety vest", "safety-vest"},
    "boots": {"boots", "boot", "safety boots"},
}
GREEN, RED = (76, 138, 31), (31, 50, 200)  # BGR

_model = None


def get_model():
    """Load the model once, the first time it is needed."""
    global _model
    if _model is None:
        if not Path(MODEL_PATH).exists():
            raise FileNotFoundError(
                f"Model file not found: {MODEL_PATH}. Copy best.pt into this folder."
            )
        from ultralytics import YOLO  # imported here so the server starts fast

        _model = YOLO(MODEL_PATH)
    return _model


def canonical(name):
    name = name.strip().lower()
    for key, names in ALIASES.items():
        if name in names:
            return key
    return None


def center_inside(inner, outer):
    cx, cy = (inner[0] + inner[2]) / 2, (inner[1] + inner[3]) / 2
    return outer[0] <= cx <= outer[2] and outer[1] <= cy <= outer[3]


def check_workers(boxes, required):
    """For every person box, look for the PPE that sits on the right part of the body."""
    workers = []
    for i, p in enumerate(boxes["person"], 1):
        height = p[3] - p[1]
        head_zone = [p[0], p[1], p[2], p[1] + height * 0.5]   # upper half
        feet_zone = [p[0], p[1] + height * 0.6, p[2], p[3]]   # lower 40%
        found = {
            "helmet": any(center_inside(h, head_zone) for h in boxes["helmet"]),
            "vest": any(center_inside(v, p) for v in boxes["vest"]),
            "boots": any(center_inside(b, feet_zone) for b in boxes["boots"]),
        }
        missing = [item for item in required if not found[item]]
        workers.append(
            {"id": i, "box": p, "found": found, "missing": missing, "ok": not missing}
        )
    return workers


def draw_workers(img, workers):
    """Outline each worker in green (compliant) or red (violation) and number them."""
    for w in workers:
        x1, y1, x2, y2 = (int(v) for v in w["box"])
        color = GREEN if w["ok"] else RED
        cv2.rectangle(img, (x1, y1), (x2, y2), color, 3)
        label = f"Worker {w['id']}: " + ("OK" if w["ok"] else "MISSING PPE")
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        top = max(y1 - th - 10, 0)
        cv2.rectangle(img, (x1, top), (x1 + tw + 10, top + th + 10), color, -1)
        cv2.putText(img, label, (x1 + 5, top + th + 3),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
    return img


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/detect", methods=["POST"])
def detect():
    upload = request.files.get("image")
    if upload is None:
        return jsonify(error="No image received."), 400

    img = cv2.imdecode(np.frombuffer(upload.read(), np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return jsonify(error="That file could not be read as an image."), 400

    try:
        conf = min(max(float(request.form.get("conf", 0.4)), 0.05), 0.95)
    except ValueError:
        conf = 0.4
    required = [r for r in request.form.getlist("required") if r in ("helmet", "vest", "boots")]
    if not required:
        required = ["helmet", "vest"]

    try:
        model = get_model()
    except FileNotFoundError as e:
        return jsonify(error=str(e)), 500

    start = time.time()
    result = model.predict(img, conf=conf, verbose=False)[0]
    annotated = result.plot()  # already BGR, which is what OpenCV expects
    ms = round((time.time() - start) * 1000)

    boxes = {k: [] for k in ALIASES}
    for box, cls in zip(result.boxes.xyxy.tolist(), result.boxes.cls.tolist()):
        key = canonical(model.names[int(cls)])
        if key:
            boxes[key].append(box)

    workers = check_workers(boxes, required)
    annotated = draw_workers(annotated, workers)

    ok, buf = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 90])
    data_url = "data:image/jpeg;base64," + base64.b64encode(buf).decode()

    return jsonify(
        image=data_url,
        ms=ms,
        required=required,
        counts={k: len(v) for k, v in boxes.items()},
        workers=[{k: w[k] for k in ("id", "ok", "found", "missing")} for w in workers],
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
