# Fake ID Card Detector

Forensic ID tampering detector that classifies an ID image as Genuine, Suspicious, or Fake with reasons and admin-defined rules.

## Architecture

```mermaid
flowchart TD
    A[User uploads ID image] --> B[app.py /api/analyze]
    B --> C[rules_store.load_rules]
    C --> D{admin_rules.json exists}
    D -- yes --> E[Load admin rules + merge with defaults]
    D -- no --> F[Use built-in defaults]
    E --> G[detector.analyze]
    F --> G

    G --> H[Image forensics]
    G --> I[OCR + text analysis]
    G --> J[Admin rule checks]

    H --> H1[ELA score + heatmap]
    H --> H2[Noise consistency score]
    H --> H3[Sharpness consistency score]
    H --> H4[Long-edge detection score]

    I --> I1[EasyOCR readtext]
    I --> I2[OCR confidence + size variance]
    I --> I3[Field validity: ID pattern, DOB]

    J --> J1[Banned keywords]
    J --> J2[Required keywords]
    J --> J3[Required ID regex]
    J --> J4[Banned ID regex]

    H1 --> K[Weighted fusion]
    H2 --> K
    H3 --> K
    H4 --> K
    I2 --> K
    I3 --> K
    J1 --> K
    J2 --> K
    J3 --> K
    J4 --> K

    K --> L[Compute fake_probability]
    L --> M{forced_fake?}
    M -- yes --> N[Verdict = FAKE]
    M -- no --> O{prob >= threshold_fake}
    O -- yes --> N
    O -- no --> P{prob >= threshold_suspicious}
    P -- yes --> Q[Verdict = SUSPICIOUS]
    P -- no --> R[Verdict = GENUINE]

    N --> S[Build reasons + component scores]
    Q --> S
    R --> S
    S --> T[Save ELA heatmap + annotated image]
    T --> U[Return JSON to frontend]
    U --> V[index.html renders verdict, reasons, scores, images]

    W[Admin tab] --> X[POST /api/rules]
    X --> Y[rules_store.save_rules]
    Y --> Z[Write admin_rules.json]
```

## How it works

1. Admin rules are loaded from `admin_rules.json`; if missing, built-in defaults apply.
2. Uploaded ID image is stored and sent through the analysis pipeline.
3. Image forensics run: Error Level Analysis, noise consistency, sharpness consistency, and long-edge detection.
4. OCR (EasyOCR) extracts text; OCR confidence, text size consistency, and field validity are checked.
5. Admin rules are applied: banned keywords, required keywords, required/banned ID regex, thresholds.
6. Signal scores are weighted and fused into a fake probability.
7. Verdict is assigned (Genuine/Suspicious/Fake), with a forced-FAKE override for banned keyword or ID matches.
8. Results return with reasons, per-signal scores, ELA heatmap, annotated image, and extracted OCR text.

## Deliverables

- `app.py` — FastAPI server, routes, static image serving.
- `detector.py` — image forensics, OCR, fusion, verdict logic.
- `rules_store.py` — default rules, load/save, validation and clamping.
- `index.html` — single-page frontend with Scan and Admin tabs.
- `requirements.txt` — Python dependencies.
- `mksample.py` — optional generator for a test ID image.
- `admin_rules.json` — created at runtime when admin saves rules.
- `uploads/` and `debug_out/` — created at runtime for input and generated artifacts.

## Limitations

- Heuristic prototype, not certified forgery detection.
- Does not verify identity against any database.
- Does not template-match against an official card design.
- Does not detect physical forgeries photographed cleanly.
- Does not detect AI-generated cards.
- No physical security features checked (hologram, UV, microprint).
- Weights and thresholds are hand-tuned, not learned.
- Not tested on a labeled dataset; no accuracy metrics produced.
- EasyOCR model download happens on first run.

## Setup

- Python 3.9 or higher.
- No environment variables required.
- Install: `pip install -r requirements.txt`
- Run: `python app.py`
- Open: `http://localhost:8000`
- First run downloads EasyOCR models (~100 MB).

Note: the pipeline was run locally on generated sample images only. It was not validated end-to-end on a real ID dataset, and no formal accuracy or false-positive testing was performed.