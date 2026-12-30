import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image, ImageFont

from barcode import encode, parse_bits
from database import demo_students
from detector import detect
from generate import ISSUED, REGISTRY, SAMPLES, build_if_needed, make_card, draw_portrait, draw_barcode


class CardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build_if_needed()
        cls.students = demo_students()

    def check_image(self, path):
        return detect(path.read_bytes(), find=self.students.get)

    def test_registered_cards(self):
        self.assertEqual(len(self.students), 100)
        for student in self.students.values():
            student_id = student["student_id"]
            with self.subTest(student_id=student_id):
                result = self.check_image(REGISTRY / f"{student_id}.png")
                self.assertEqual(result["verdict"], "Genuine")
                self.assertEqual(result["sid"], student_id)

    def test_downloaded_cards(self):
        for student in self.students.values():
            student_id = student["student_id"]
            with self.subTest(student_id=student_id):
                result = self.check_image(ISSUED / f"{student_id}.png")
                self.assertEqual(result["verdict"], "Genuine")
                self.assertEqual(result["sid"], student_id)

    def test_different_local_font(self):
        student = self.students["26010458"]
        filename = student["student_id"] + ".png"

        def scan(image):
            data = BytesIO()
            image.save(data, format="PNG")
            return detect(data.getvalue(), find=self.students.get)

        with TemporaryDirectory() as directory, patch("detector.ROOT", Path(directory)):
            local = Path(directory) / "registry"
            issued = Path(directory) / "issued"
            local.mkdir()
            issued.mkdir()
            (issued / filename).write_bytes((ISSUED / filename).read_bytes())
            with patch("generate.get_font", side_effect=lambda n: ImageFont.load_default(size=n)):
                local_card = make_card(student, 0)
            local_card.save(local / filename)
            self.assertEqual(scan(local_card)["verdict"], "Genuine")

            with Image.open(issued / filename) as original:
                report = scan(original)
                self.assertEqual(report["verdict"], "Genuine")
                self.assertEqual(report["reference_folder"], "issued")
                self.assertEqual(report["weak"], [])

                mixed = original.copy()
                mixed.paste(local_card.crop((300, 154, 790, 220)), (300, 154))
                self.assertNotEqual(scan(mixed)["verdict"], "Genuine")

                altered = original.copy()
                draw_portrait(altered, 2)
                self.assertEqual(scan(altered)["verdict"], "Fake")

            with Image.open(ISSUED / "NV-26-1047.png") as leah:
                swapped = leah.copy()
                draw_barcode(swapped, student["barcode"])
                self.assertEqual(scan(swapped)["verdict"], "Fake")

    def test_samples(self):
        expected = {
            "maya": "Genuine",
            "arjun": "Genuine",
            "leah": "Genuine",
            "swapped": "Fake",
            "altered": "Fake",
            "blurred": "Suspicious",
            "unregistered": "Suspicious",
        }
        for name, verdict in expected.items():
            with self.subTest(sample=name):
                report = self.check_image(SAMPLES / f"{name}.png")
                self.assertEqual(report["verdict"], verdict)
                self.assertTrue(report["reasons"])

    def test_portrait_mismatch(self):
        report = self.check_image(SAMPLES / "altered.png")
        self.assertIn("Portrait differs from the registered card.", report["reasons"])

    def test_changed_names(self):
        examples = Path(__file__).resolve().parent / "examples"
        for suffix in ("1045", "1046", "1047"):
            student_id = f"NV-26-{suffix}"
            with self.subTest(student=student_id):
                result = self.check_image(examples / f"NameTest-{student_id}.png")
                self.assertEqual(result["sid"], student_id)
                self.assertEqual(result["verdict"], "Fake")
                fields = [result["zones"][i].label for i in result["weak"]]
                self.assertEqual(fields, ["Name"])

    def test_barcode(self):
        for code in self.students:
            self.assertEqual(parse_bits(encode(code)), code)
        with self.assertRaises(ValueError):
            encode("26010473")


if __name__ == "__main__":
    unittest.main()
