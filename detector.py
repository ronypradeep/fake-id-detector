# core detection logic, reads weights + custom rules from rules_store

import cv2
import numpy as np
import easyocr
import os
import re
from datetime import datetime

_reader = None

def get_reader():
    global _reader
    if _reader is None:
        print("loading easyocr once...")
        _reader = easyocr.Reader(['en'], gpu=False)
    return _reader


def to_gray(im):
    return im if len(im.shape) == 2 else cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)


def ela(im, q=90):
    ok, buf = cv2.imencode('.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, q])
    recomp = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    d = cv2.absdiff(im, recomp)
    dg = to_gray(d).astype(np.float32)

    vis = np.clip(dg * 15, 0, 255).astype(np.uint8)
    heat = cv2.applyColorMap(vis, cv2.COLORMAP_JET)

    cut = dg.mean() + 2.5 * dg.std()
    frac = (dg > cut).sum() / dg.size
    return float(np.clip(frac * 8, 0, 1)), heat


def noise_check(im):
    g = to_gray(im).astype(np.float32)
    resid = g - cv2.GaussianBlur(g, (5, 5), 0)
    h, w = resid.shape
    vals = []
    for r in range(3):
        for c in range(3):
            b = resid[r*h//3:(r+1)*h//3, c*w//3:(c+1)*w//3]
            if b.size:
                vals.append(b.std())
    vals = np.array(vals)
    cvv = vals.std() / (vals.mean() + 1e-6)
    return float(np.clip(cvv * 1.5, 0, 1))


def sharp_check(im):
    g = to_gray(im).astype(np.float32)
    h, w = g.shape
    vs = []
    for r in range(3):
        for c in range(3):
            b = g[r*h//3:(r+1)*h//3, c*w//3:(c+1)*w//3]
            if b.size > 50:
                vs.append(cv2.Laplacian(b, cv2.CV_32F).var())
    vs = np.array(vs)
    if vs.mean() < 1e-6:
        return 1.0
    cvv = vs.std() / (vs.mean() + 1e-6)
    return float(np.clip(cvv * 0.4, 0, 1))


def edge_check(im):
    g = to_gray(im)
    e = cv2.Canny(g, 50, 150)
    ls = cv2.HoughLinesP(e, 1, np.pi/180, 60, minLineLength=40, maxLineGap=10)
    if ls is None:
        return 0.0
    n = sum(1 for l in ls if np.hypot(l[0][2]-l[0][0], l[0][3]-l[0][1]) > 150)
    return float(min(n / 25.0, 1.0))


def read_fields(im):
    res = get_reader().readtext(im)
    return [{"text": t.strip(), "conf": float(c), "bbox": b} for b, t, c in res]


def text_check(lines, rules):
    if len(lines) < 3:
        return 0.6, ["barely any text found, might be blank/fake"]

    avg = float(np.mean([l["conf"] for l in lines]))
    hs = []
    for l in lines:
        bb = np.array(l["bbox"])
        hs.append(bb[:,1].max() - bb[:,1].min())
    hs = np.array(hs)
    hvar = hs.std() / (hs.mean() + 1e-6)

    sc = 0.0
    rs = []
    min_conf = float(rules.get("min_ocr_confidence", 0.55))
    if avg < min_conf:
        sc += 0.35
        rs.append(f"ocr confidence low ({avg:.2f} < {min_conf:.2f}) - text looks pasted or blurry")
    if hvar > 0.55:
        sc += 0.30
        rs.append(f"text sizes inconsistent (var {hvar:.2f}) - possible font mismatch")
    return float(np.clip(sc, 0, 1)), rs


def field_check(lines, rules):
    txt = " ".join(l["text"] for l in lines)
    up = txt.upper()
    sc = 0.0
    rs = []
    forced = False

    # default id number pattern
    if not re.search(r'\b[A-Z0-9]{6,15}\b', up):
        sc += 0.15
        rs.append("no id number pattern found")

    # admin: required id regex
    req_id = rules.get("required_id_regex", "").strip()
    if req_id:
        try:
            if not re.search(req_id, up):
                sc += 0.30
                rs.append(f"id does not match admin required pattern ({req_id})")
        except re.error:
            rs.append("admin regex invalid (skipped)")

    # admin: banned id regex -> force fake
    ban_id = rules.get("banned_id_regex", "").strip()
    if ban_id:
        try:
            if re.search(ban_id, up):
                sc += 0.6
                rs.append(f"id matches banned pattern ({ban_id})")
                if rules.get("force_fake_on_banned_id", True):
                    forced = True
        except re.error:
            rs.append("admin banned-id regex invalid (skipped)")

    # admin: banned keywords (e.g. 'sample', 'specimen') -> force fake
    banned_kw = rules.get("banned_keywords", [])
    for kw in banned_kw:
        if kw and kw.lower() in up.lower():
            sc += 0.5
            rs.append(f"banned keyword found: '{kw}'")
            if rules.get("force_fake_on_banned_keyword", True):
                forced = True

    # admin: required keywords -> missing = suspicious bump
    req_kw = rules.get("required_keywords", [])
    for kw in req_kw:
        if kw and kw.lower() not in up.lower():
            sc += 0.20
            rs.append(f"required keyword missing: '{kw}'")

    # dob sanity
    m = re.search(r'(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})', txt)
    if m:
        try:
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if y < 100:
                y += 2000 if y < 30 else 1900
            datetime(y, mo, d)
            if y > datetime.now().year:
                sc += 0.1
                rs.append("dob in the future")
        except ValueError:
            sc += 0.1
            rs.append("dob is not a real date")

    return float(np.clip(sc, 0, 1)), rs, forced


def analyze(image_path, rules):
    im = cv2.imread(image_path)
    if im is None:
        return None, None, None

    h, w = im.shape[:2]
    if max(h, w) > 1200:
        s = 1200 / max(h, w)
        im = cv2.resize(im, (int(w*s), int(h*s)))

    s_ela, heat = ela(im)
    s_noise = noise_check(im)
    s_sharp = sharp_check(im)
    s_edge = edge_check(im)

    lines = read_fields(im)
    s_text, text_rs = text_check(lines, rules)
    s_field, field_rs, forced = field_check(lines, rules)

    parts = {
        "ela": s_ela, "noise": s_noise, "sharp": s_sharp,
        "edge": s_edge, "text": s_text, "field": s_field,
    }

    wts = rules.get("weights", {})
    tot = sum(wts.values()) or 1.0
    prob = sum(wts.get(k, 0) * parts[k] for k in parts) / tot

    # thresholds from admin
    t_fake = float(rules.get("threshold_fake", 0.55))
    t_susp = float(rules.get("threshold_suspicious", 0.30))

    if forced:
        verdict = "FAKE"
    elif prob >= t_fake:
        verdict = "FAKE"
    elif prob >= t_susp:
        verdict = "SUSPICIOUS"
    else:
        verdict = "GENUINE"

    reasons = text_rs + field_rs
    if s_ela > 0.4:
        reasons.append(f"ela shows heavy recompression error ({s_ela:.2f}) - probably edited")
    if s_noise > 0.5:
        reasons.append(f"sensor noise not uniform ({s_noise:.2f}) - possible pasted region")
    if s_sharp > 0.5:
        reasons.append(f"sharpness inconsistent ({s_sharp:.2f}) - tampered text/photo")
    if s_edge > 0.5:
        reasons.append(f"too many long straight edges ({s_edge:.2f}) - digital overlay?")
    if not reasons:
        reasons.append("nothing suspicious detected")

    result = {
        "verdict": verdict,
        "fake_probability": round(float(prob), 3),
        "forced_fake": bool(forced),
        "component_scores": {k: round(float(v), 3) for k, v in parts.items()},
        "reasons": reasons,
        "ocr_text": [l["text"] for l in lines][:40],
        "thresholds": {"fake": t_fake, "suspicious": t_susp},
    }
    return result, im, heat