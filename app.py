import argparse
import json
import math
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from PIL import Image

import database
from database import ROOT
from detector import detect
from generate import build_if_needed


MAX_BYTES = 10 * 1024 * 1024
ADDRESS = ("127.0.0.1", 5050)


def public_files():
    files = {"/", "/index.html", "/app.js", "/style.css", "/align.js"}
    for folder in ("samples", "registry", "issued"):
        for path in (ROOT / folder).glob("*.png"):
            files.add(f"/{folder}/{path.name}")
    return files


def crop_size(headers):
    if "X-Width" not in headers and "X-Height" not in headers:
        return None

    width = float(headers.get("X-Width", 0))
    height = float(headers.get("X-Height", 0))
    if not all(math.isfinite(value) and value > 0 for value in (width, height)):
        raise ValueError("Invalid crop dimensions")
    return width, height


class CardHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def send_head(self):
        if urlsplit(self.path).path not in self.server.files:
            self.send_error(404)
            return None
        return super().send_head()

    def do_POST(self):
        if self.path != "/check":
            return self.send_error(404)

        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= MAX_BYTES:
                return self.send_error(413)

            image = self.rfile.read(length)
            report = detect(image, crop_size(self.headers), self.server.find_student)
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
            return self.send_error(400, "Invalid image")
        except Exception as error:
            self.log_error("Registry error: %s", type(error).__name__)
            return self.send_error(503, "Registry unavailable")

        body = json.dumps(report).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def serve(demo=False):
    if demo:
        find_student = database.demo_students().get
        print("Using the offline student registry.")
    else:
        database.start()
        find_student = database.lookup

    build_if_needed()
    with ThreadingHTTPServer(ADDRESS, CardHandler) as server:
        server.files = public_files()
        server.find_student = find_student
        print(f"CardLens is running at http://{ADDRESS[0]}:{ADDRESS[1]}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true")
    serve(parser.parse_args().demo)
