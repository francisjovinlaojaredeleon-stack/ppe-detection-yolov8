# Site PPE Check (YOLOv8 + Flask)

## Setup (once)
1. Copy your trained `best.pt` into this folder.
2. Open a terminal in this folder and run:

       python -m venv venv
       venv\Scripts\activate          (Windows)   |   source venv/bin/activate   (Mac/Linux)
       pip install -r requirements.txt

   The first install is big (PyTorch), so do it with good internet before presentation day.

## Run
    python app.py
Then open http://localhost:5000 in your browser. No internet or GPU needed.

## Use a different weights path
    set PPE_MODEL=C:\path\to\best.pt        (Windows)
    export PPE_MODEL=/path/to/best.pt       (Mac/Linux)

## Files
- app.py                  Flask server, model loading, compliance logic
- templates/index.html    page structure
- static/style.css        styling
- static/app.js           upload, calls /api/detect, draws the report
