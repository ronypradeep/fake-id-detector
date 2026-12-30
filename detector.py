import re
from io import BytesIO
from typing import NamedTuple

import numpy as np
from PIL import Image, ImageOps

from barcode import decode_barcode
from database import ROOT, lookup


class Region(NamedTuple):
    label: str
    x: int
    y: int
    width: int
    height: int
    threshold: float


REGIONS = [
    Region("University header", 14, 8, 280, 31, 0.86),
    Region("Student number", 153, 157, 130, 22, 0.98),
    Region("Name", 151, 78, 225, 30, 0.91),
    Region("Portrait", 20, 68, 114, 142, 0.95),
    Region("Program", 153, 114, 180, 20, 0.90),
    Region("Expiry", 303, 156, 74, 23, 0.98),
    Region("Barcode layout", 164, 190, 210, 27, 0.65),
]


def read_image(source):
    with Image.open(source, formats=["JPEG", "PNG", "WEBP"]) as image:
        if image.width * image.height > 25_000_000:
            raise ValueError("Image too large")
        return ImageOps.exif_transpose(image).convert("L")


def pixels(image):
    return np.asarray(image.resize((400, 250), Image.Resampling.BOX), dtype=float)


def centered_patch(image, x, y, region):
    patch = image[y:y + region.height, x:x + region.width]
    return patch - patch.mean()


def similarity(image, reference, region):
    target = centered_patch(reference, region.x, region.y, region)
    target_energy = np.sum(target ** 2)
    best_score = -1.0

    for y in range(region.y - 2, region.y + 3):
        for x in range(region.x - 2, region.x + 3):
            patch = centered_patch(image, x, y, region)
            scale = np.sqrt(target_energy * np.sum(patch ** 2))
            score = np.sum(patch * target) / scale if scale else 0.0
            best_score = max(best_score, score)

    return float(best_score)


def classify(scores, mismatches):
    if not mismatches:
        return "Genuine"

    header, number, name, portrait, program, expiry, barcode = scores
    if header <= 0.86 or barcode <= 0.75:
        return "Suspicious"

    wrong_student = number < 0.94 and name < 0.80 and portrait < 0.90
    major_difference = portrait < 0.78 or min(number, name, program, expiry) < 0.68
    close_matches = sum(score > 0.88 for score in scores)

    if wrong_student or (major_difference and close_matches >= 4):
        return "Fake"
    return "Suspicious"


def review(reason):
    return {
        "verdict": "Suspicious",
        "known": False,
        "reasons": [reason],
        "s": [],
        "weak": [],
        "zones": REGIONS,
    }


def match_reference(submitted, student_id):
    best = None
    for folder in ("registry", "issued"):
        reference = read_image(ROOT / folder / f"{student_id}.png")
        original = pixels(reference)
        scores = [similarity(submitted, original, region) for region in REGIONS]
        mismatches = [i for i, region in enumerate(REGIONS) if scores[i] < region.threshold]
        if not mismatches:
            return folder, scores, mismatches

        if best is None or sum(scores) > sum(best[1]):
            best = folder, scores, mismatches

    return best


def compare_card(image, student):
    student_id = student["student_id"]
    if not re.fullmatch(r"NV-26-[0-9]{4}", student_id):
        raise ValueError("Invalid registry ID")

    folder, scores, mismatches = match_reference(pixels(image), student_id)
    reasons = [f"Barcode {student['barcode']} maps to {student_id}."]
    for index in mismatches:
        reasons.append(f"{REGIONS[index].label} differs from the registered card.")
    if not mismatches:
        reasons.append("All seven regions match the registered card.")

    return {
        "verdict": classify(scores, mismatches),
        "known": True,
        "reference_folder": folder,
        "name": student["full_name"],
        "sid": student_id,
        "reasons": reasons,
        "s": scores,
        "weak": mismatches,
        "zones": REGIONS,
    }


def detect(data, crop_size=None, find=lookup):
    image = read_image(BytesIO(data))
    width, height = crop_size or image.size
    if width < 360 or height < 215 or abs(width / height - 1.6) > 0.11:
        return review("Use a clear landscape card. Try Align photo.")

    barcode = decode_barcode(image)
    if not barcode:
        return review("No readable EAN-8 barcode with a valid check digit. Check the crop and focus.")

    student = find(barcode)
    if not student:
        return review(f"Barcode {barcode} is absent from the student registry.")

    return compare_card(image, student)
