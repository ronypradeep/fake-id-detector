import random
import tarfile
from io import BytesIO
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from barcode import check_digit, encode
from database import ROOT, demo_students


ISSUED = ROOT / "issued"
REGISTRY = ROOT / "registry"
SAMPLES = ROOT / "samples"
PORTRAITS = ROOT / "portraits"
PORTRAIT_BOX = (38, 133, 271, 423)
SAMPLE_CODES = {"maya": "26010458", "arjun": "26010465", "leah": "26010472"}
SAMPLE_NAMES = [*SAMPLE_CODES, "blurred", "altered", "swapped", "unregistered"]


@lru_cache
def get_font(size):
    for filename in ("DejaVuSans-Bold.ttf", "arialbd.ttf"):
        try:
            return ImageFont.truetype(filename, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def label(draw, x, y, text, size, color="#873f2b", width=450):
    while size > 1 and get_font(size).getlength(text) > width:
        size -= 1
    draw.text((x, y), text, font=get_font(size), fill=color, anchor="lt")


def draw_barcode(card, code):
    draw = ImageDraw.Draw(card)
    draw.rectangle((300, 370, 770, 450), "white")
    for index, bit in enumerate(encode(code)):
        if bit == "1":
            left = 334 + index * 6
            draw.rectangle((left, 378, left + 5, 440), "black")


def draw_portrait(card, index, student_id=None):
    if index < 3:
        path = PORTRAITS / f"{index}.png"
        if path.is_file():
            with Image.open(path) as portrait:
                card.paste(portrait, PORTRAIT_BOX[:2])
            return

        if student_id is None:
            student_id = tuple(demo_students().values())[index]["student_id"]
        with Image.open(ISSUED / f"{student_id}.png") as issued_card:
            card.paste(issued_card.crop(PORTRAIT_BOX), PORTRAIT_BOX[:2])
        return

    draw = ImageDraw.Draw(card)
    rng = random.Random(index)
    x = rng.randint(137, 169)
    skin = rng.choice(["#ad6841", "#ffbf80", "#ce8454", "#ffdbac"])
    background = rng.choice(["#badddf", "#ead6ff", "#ffd69f"])
    hair = "#422928"
    draw.rectangle((38, 133, 270, 422), background)
    draw.rounded_rectangle((x - 77, 150, x + 77, rng.randint(260, 365)), 62, hair)
    draw.ellipse((x - 63, 175, x + 63, 332), skin)
    draw.pieslice((x - 68, 148, x + 68, 245), 180, 360, hair)

    eye_y = rng.randint(230, 260)
    for eye_x in (x - 26, x + 26):
        draw.ellipse((eye_x - 5, eye_y, eye_x + 5, eye_y + 12), "#352221")
        if index % 2:
            lens = (eye_x - 20, eye_y - 15, eye_x + 20, eye_y + 25)
            draw.ellipse(lens, outline="#382827", width=4)

    draw.arc((x - 19, 275, x + 19, 302), 10, 170, "#823726", 4)
    shirt = rng.choice(["#275364", "#ad384d", "#824878"])
    draw.chord((x - 99, 331, x + 99, 513), 180, 360, shirt)


def make_card(student, index):
    card = Image.new("RGB", (800, 500), "white")
    draw = ImageDraw.Draw(card)
    draw.rectangle((0, 0, 800, 94), "#89432c")
    draw.rectangle((0, 472, 800, 500), "#89432c")
    label(draw, 34, 28, "NORTHVALE UNIVERSITY", 33, "white", 560)
    label(draw, 650, 35, "DEMO", 22, "white")
    label(draw, 308, 123, "STUDENT IDENTITY CARD", 19)
    label(draw, 308, 165, student["full_name"], 41)
    label(draw, 308, 235, student["program"], 25)
    label(draw, 308, 296, "STUDENT NUMBER", 15)
    label(draw, 308, 322, student["student_id"], 29)
    label(draw, 610, 296, "VALID UNTIL", 15)
    label(draw, 610, 322, student["expiry"], 25)
    draw_portrait(card, index, student["student_id"])
    draw_barcode(card, student["barcode"])
    return card


def create_samples(students):
    for name, barcode in SAMPLE_CODES.items():
        source = REGISTRY / (students[barcode]["student_id"] + ".png")
        (SAMPLES / f"{name}.png").write_bytes(source.read_bytes())

    with Image.open(SAMPLES / "leah.png") as original:
        original.filter(ImageFilter.GaussianBlur(6)).save(SAMPLES / "blurred.png")
        altered = original.copy()
        draw_portrait(altered, 0, students[SAMPLE_CODES["maya"]]["student_id"])
        altered.save(SAMPLES / "altered.png")

        swapped = original.copy()
        draw_barcode(swapped, SAMPLE_CODES["maya"])
        swapped.save(SAMPLES / "swapped.png")

        unknown = original.copy()
        draw_barcode(unknown, "2699999" + check_digit("2699999"))
        unknown.save(SAMPLES / "unregistered.png")


def prepare_issued_cards(students, force=False):
    ISSUED.mkdir(exist_ok=True)
    pending = {}
    for student in students.values():
        student_id = student["student_id"]
        destination = ISSUED / f"{student_id}.png"
        if force or not destination.is_file() or not destination.stat().st_size:
            pending[f"{student_id}.ppm"] = destination

    if not pending:
        return

    with tarfile.open(ROOT / "issued.tar.xz", "r|xz") as archive:
        for item in archive:
            if item.name not in pending or not item.isfile():
                continue
            path = pending.pop(item.name)
            with archive.extractfile(item) as source:
                data = source.read()
            with Image.open(BytesIO(data), formats=["PPM"]) as card:
                if card.size != (800, 500):
                    raise ValueError("Unexpected demo card dimensions")
                temp = path.with_suffix(".tmp")
                card.save(temp, format="PNG", compress_level=2)
                temp.replace(path)

    if pending:
        raise ValueError("Incomplete issued card set")


def build_if_needed(force=False):
    REGISTRY.mkdir(exist_ok=True)
    SAMPLES.mkdir(exist_ok=True)
    students = demo_students()
    prepare_issued_cards(students, force)
    refresh_samples = force

    for index, student in enumerate(students.values()):
        path = REGISTRY / (student["student_id"] + ".png")
        if force or not path.is_file() or not path.stat().st_size:
            make_card(student, index).save(path)
            refresh_samples = True

    files = [SAMPLES / f"{name}.png" for name in SAMPLE_NAMES]
    if refresh_samples or any(not path.is_file() or not path.stat().st_size for path in files):
        create_samples(students)


if __name__ == "__main__":
    build_if_needed(force=True)
