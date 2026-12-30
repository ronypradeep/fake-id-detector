from collections import Counter

import numpy as np


LEFT = (
    "0001101", "0011001", "0010011", "0111101", "0100011",
    "0110001", "0101111", "0111011", "0110111", "0001011",
)
RIGHT = tuple(pattern.translate(str.maketrans("01", "10")) for pattern in LEFT)
EDGE = "101"
MIDDLE = "01010"
MODULE_COUNT = 67
MIN_READS = 5


def check_digit(digits):
    total = 3 * sum(map(int, digits[::2])) + sum(map(int, digits[1::2]))
    return str(-total % 10)


def encode(code):
    if len(code) != 8 or not code.isdigit() or code[-1] != check_digit(code[:7]):
        raise ValueError("Invalid EAN-8 number")

    left = "".join(LEFT[int(digit)] for digit in code[:4])
    right = "".join(RIGHT[int(digit)] for digit in code[4:])
    return EDGE + left + MIDDLE + right + EDGE


def read_digits(bits, patterns):
    return "".join(str(patterns.index(bits[i:i + 7])) for i in range(0, 28, 7))


def parse_bits(bits):
    if not bits.startswith(EDGE) or not bits.endswith(EDGE) or bits[31:36] != MIDDLE:
        return None

    try:
        code = read_digits(bits[3:31], LEFT) + read_digits(bits[36:64], RIGHT)
    except ValueError:
        return None

    return code if check_digit(code[:7]) == code[-1] else None


def scan_line(line):
    low, high = np.percentile(line, [10, 90])
    if high - low < 50:
        return None

    is_bar = line < (low + high) / 2
    positions = np.flatnonzero(is_bar)
    if len(positions) < 60:
        return None

    start = positions[0]
    width = positions[-1] + 1 - start
    if not 300 <= width <= 435:
        return None

    centers = start + (np.arange(MODULE_COUNT) + 0.5) * width / MODULE_COUNT
    bits = "".join("1" if dark else "0" for dark in is_bar[centers.astype(int)])
    return parse_bits(bits)


def decode_barcode(image):
    pixels = np.asarray(image.convert("L").resize((800, 500)))
    lines = pixels[378:441:5, 300:770]
    reads = Counter(filter(None, map(scan_line, lines)))

    if len(reads) != 1:
        return None

    code, count = reads.most_common(1)[0]
    return code if count >= MIN_READS else None
