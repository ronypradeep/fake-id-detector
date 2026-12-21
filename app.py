# main app - serves the html and the api

from fastapi import FastAPI, UploadFile, File, Body
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import os, uuid
import cv2

from detector import analyze
from rules_store import load_rules, save_rules, DEFAULTS

app = FastAPI(title="Fake ID Detector")

UPLOAD_DIR = "uploads"
DEBUG_DIR = "debug_out"
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(DEBUG_DIR, exist_ok=True)

# serve generated images so frontend can show them
app.mount("/debug", StaticFiles(directory=DEBUG_DIR), name="debug")


@app.get("/", response_class=HTMLResponse)
def index():
    with open("index.html") as f:
        return f.read()


@app.get("/api/rules")
def get_rules():
    return load_rules()


@app.post("/api/rules")
def post_rules(payload: dict = Body(...)):
    # admin submits new rules
    saved = save_rules(payload)
    return {"ok": True, "rules": saved}


@app.post("/api/rules/reset")
def reset_rules():
    if os.path.exists("admin_rules.json"):
        os.remove("admin_rules.json")
    return {"ok": True, "rules": DEFAULTS}


@app.post("/api/analyze")
async def api_analyze(file: UploadFile = File(...)):
    rules = load_rules()

    ext = os.path.splitext(file.filename)[1] or ".jpg"
    uid = uuid.uuid4().hex[:8]
    path = os.path.join(UPLOAD_DIR, f"{uid}{ext}")
    with open(path, "wb") as f:
        f.write(await file.read())

    result, im, heat = analyze(path, rules)
    if result is None:
        return JSONResponse({"error": "could not read image"}, status_code=400)

    # save heatmap + annotated
    ela_path = os.path.join(DEBUG_DIR, f"ela_{uid}.jpg")
    cv2.imwrite(ela_path, heat)

    # annotated
    h, w = im.shape[:2]
    canvas = im.copy()
    cmap = {"GENUINE": (0, 200, 0), "SUSPICIOUS": (0, 150, 255), "FAKE": (0, 0, 255)}
    cv2.rectangle(canvas, (0, 0), (w, 50), cmap[result["verdict"]], -1)
    cv2.putText(canvas, f"{result['verdict']}  ({result['fake_probability']*100:.0f}% fake)",
                (12, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
    ann_path = os.path.join(DEBUG_DIR, f"annotated_{uid}.jpg")
    cv2.imwrite(ann_path, canvas)

    result["images"] = {
        "original": f"/debug/{os.path.basename(ann_path)}",
        "ela": f"/debug/{os.path.basename(ela_path)}",
    }
    result["file"] = file.filename
    return result


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)