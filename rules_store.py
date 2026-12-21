# stores admin-defined rules in a json file
# if file doesnt exist or is empty, we fall back to defaults in detector

import json, os

RULES_FILE = "admin_rules.json"

DEFAULTS = {
    # thresholds for verdict
    "threshold_fake": 0.55,
    "threshold_suspicious": 0.30,

    # weights (sum should be ~1 but we normalize anyway)
    "weights": {
        "ela": 0.25,
        "noise": 0.20,
        "sharp": 0.15,
        "edge": 0.10,
        "text": 0.20,
        "field": 0.10,
    },

    # custom admin rules, all optional / empty by default
    "banned_keywords": [],       # e.g. ["sample", "demo", "template", "specimen"]
    "required_keywords": [],     # e.g. ["NAME", "ID", "DOB"] -> missing = suspicious
    "required_id_regex": "",     # e.g. "^[A-Z]{2}\\d{8}$"
    "banned_id_regex": "",       # e.g. "000000|123456"
    "min_ocr_confidence": 0.55,  # below this = suspicious
    "max_fake_score": 1.0,       # hard cap for sanity

    # if any of these fire -> force FAKE regardless of score
    "force_fake_on_banned_keyword": True,
    "force_fake_on_banned_id": True,
}


def load_rules():
    if not os.path.exists(RULES_FILE):
        return dict(DEFAULTS)
    try:
        with open(RULES_FILE) as f:
            data = json.load(f)
        # merge with defaults so missing keys dont crash
        out = dict(DEFAULTS)
        for k, v in data.items():
            if k == "weights" and isinstance(v, dict):
                w = dict(DEFAULTS["weights"])
                w.update(v)
                out["weights"] = w
            else:
                out[k] = v
        return out
    except Exception as e:
        print("rules load failed, using defaults:", e)
        return dict(DEFAULTS)


def save_rules(rules):
    # normalize + clamp so admin cant break the app
    merged = dict(DEFAULTS)
    merged.update(rules)

    # clamp thresholds
    merged["threshold_fake"] = float(merged.get("threshold_fake", 0.55))
    merged["threshold_suspicious"] = float(merged.get("threshold_suspicious", 0.30))
    if merged["threshold_fake"] <= merged["threshold_suspicious"]:
        merged["threshold_fake"] = merged["threshold_suspicious"] + 0.05

    # clamp weights to 0..1
    w = {}
    for k, v in merged["weights"].items():
        try:
            w[k] = max(0.0, min(1.0, float(v)))
        except Exception:
            w[k] = DEFAULTS["weights"].get(k, 0.1)
    merged["weights"] = w

    # list fields
    for key in ("banned_keywords", "required_keywords"):
        val = merged.get(key, [])
        if isinstance(val, str):
            val = [x.strip() for x in val.split(",") if x.strip()]
        merged[key] = [str(x).strip() for x in val if str(x).strip()]

    merged["min_ocr_confidence"] = float(merged.get("min_ocr_confidence", 0.55))
    merged["max_fake_score"] = float(merged.get("max_fake_score", 1.0))

    with open(RULES_FILE, "w") as f:
        json.dump(merged, f, indent=2)
    return merged