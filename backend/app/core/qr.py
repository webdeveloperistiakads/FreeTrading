"""A small QR code writer (byte mode, error correction M, versions 1 to 10) for the authenticator
setup picture, so that no package has to be added for one image. The method is the standard one of
ISO/IEC 18004.

Phase: admin 2
"""

import base64

# per version: (error correction bytes per block, blocks, total codewords, alignment centres)
VERSIONS: dict[int, tuple[int, int, int, tuple[int, ...]]] = {
    1: (10, 1, 26, ()),
    2: (16, 1, 44, (6, 18)),
    3: (26, 1, 70, (6, 22)),
    4: (18, 2, 100, (6, 26)),
    5: (24, 2, 134, (6, 30)),
    6: (16, 4, 172, (6, 34)),
    7: (18, 4, 196, (6, 22, 38)),
    8: (22, 4, 242, (6, 24, 42)),
    9: (22, 5, 292, (6, 26, 46)),
    10: (26, 5, 346, (6, 28, 50)),
}
MASKS = (
    lambda x, y: (x + y) % 2 == 0,
    lambda x, y: y % 2 == 0,
    lambda x, y: x % 3 == 0,
    lambda x, y: (x + y) % 3 == 0,
    lambda x, y: (x // 3 + y // 2) % 2 == 0,
    lambda x, y: x * y % 2 + x * y % 3 == 0,
    lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
    lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0,
)


def _multiply(a: int, b: int) -> int:
    """In GF(256) with the QR polynomial."""
    result = 0
    for i in range(7, -1, -1):
        result = (result << 1) ^ ((result >> 7) * 0x11D)
        result ^= ((b >> i) & 1) * a
    return result


def error_correction(data: list[int], length: int) -> list[int]:
    """Reed-Solomon remainder of the data."""
    divisor = [0] * (length - 1) + [1]
    root = 1
    for _ in range(length):
        for j in range(length):
            divisor[j] = _multiply(divisor[j], root)
            if j + 1 < length:
                divisor[j] ^= divisor[j + 1]
        root = _multiply(root, 2)
    remainder = [0] * length
    for byte in data:
        factor = byte ^ remainder.pop(0)
        remainder.append(0)
        for i, coefficient in enumerate(divisor):
            remainder[i] ^= _multiply(coefficient, factor)
    return remainder


def format_bits(mask: int) -> int:
    data = mask  # the two bits of level M are 00
    remainder = data
    for _ in range(10):
        remainder = (remainder << 1) ^ ((remainder >> 9) * 0x537)
    return ((data << 10) | remainder) ^ 0x5412


def version_bits(version: int) -> int:
    remainder = version
    for _ in range(12):
        remainder = (remainder << 1) ^ ((remainder >> 11) * 0x1F25)
    return (version << 12) | remainder


def data_capacity(version: int) -> int:
    ecc, blocks, total, _ = VERSIONS[version]
    return total - ecc * blocks


def _codewords(payload: bytes, version: int) -> list[int]:
    count_bits = 8 if version < 10 else 16
    bits = "0100" + format(len(payload), f"0{count_bits}b")
    bits += "".join(f"{b:08b}" for b in payload)
    capacity = data_capacity(version) * 8
    bits += "0" * min(4, capacity - len(bits))
    bits += "0" * (-len(bits) % 8)
    data = [int(bits[i : i + 8], 2) for i in range(0, len(bits), 8)]
    pad = 0
    while len(data) < capacity // 8:
        data.append((0xEC, 0x11)[pad % 2])
        pad += 1
    ecc, blocks, total, _ = VERSIONS[version]
    short = total // blocks - ecc
    long_from = blocks - total % blocks
    split, corrections, at = [], [], 0
    for index in range(blocks):
        size = short + (1 if index >= long_from else 0)
        split.append(data[at : at + size])
        corrections.append(error_correction(split[-1], ecc))
        at += size
    out = [block[i] for i in range(short + 1) for block in split if i < len(block)]
    return out + [block[i] for i in range(ecc) for block in corrections]


class _Grid:
    def __init__(self, version: int) -> None:
        self.version = version
        self.size = version * 4 + 17
        self.dark = [[False] * self.size for _ in range(self.size)]
        self.fixed = [[False] * self.size for _ in range(self.size)]
        self._patterns()

    def set(self, x: int, y: int, dark: bool) -> None:
        self.dark[y][x] = dark
        self.fixed[y][x] = True

    def _patterns(self) -> None:
        size = self.size
        for i in range(size):  # timing lines
            self.set(6, i, i % 2 == 0)
            self.set(i, 6, i % 2 == 0)
        for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):  # the three finder squares
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    x, y = cx + dx, cy + dy
                    if 0 <= x < size and 0 <= y < size:
                        self.set(x, y, max(abs(dx), abs(dy)) not in (2, 4))
        centres = VERSIONS[self.version][3]
        corners = {(0, 0), (0, len(centres) - 1), (len(centres) - 1, 0)}
        for i, cx in enumerate(centres):
            for j, cy in enumerate(centres):
                if (i, j) in corners:
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        self.set(cx + dx, cy + dy, max(abs(dx), abs(dy)) != 1)
        self.write_format(0)
        if self.version >= 7:
            bits = version_bits(self.version)
            for i in range(18):
                dark = bool((bits >> i) & 1)
                a, b = size - 11 + i % 3, i // 3
                self.set(a, b, dark)
                self.set(b, a, dark)

    def write_format(self, mask: int) -> None:
        bits, size = format_bits(mask), self.size

        def bit(i: int) -> bool:
            return bool((bits >> i) & 1)

        for i in range(6):
            self.set(8, i, bit(i))
        self.set(8, 7, bit(6))
        self.set(8, 8, bit(7))
        self.set(7, 8, bit(8))
        for i in range(9, 15):
            self.set(14 - i, 8, bit(i))
        for i in range(8):
            self.set(size - 1 - i, 8, bit(i))
        for i in range(8, 15):
            self.set(8, size - 15 + i, bit(i))
        self.set(8, size - 8, True)

    def data_cells(self) -> list[tuple[int, int]]:
        """The free cells in the order the bits are written: two columns at a time, zig zag."""
        cells = []
        right = self.size - 1
        while right >= 1:
            if right == 6:
                right = 5
            for step in range(self.size):
                for x in (right, right - 1):
                    upward = (right + 1) & 2 == 0
                    y = self.size - 1 - step if upward else step
                    if not self.fixed[y][x]:
                        cells.append((x, y))
            right -= 2
        return cells

    def flip(self, mask: int, cells: list[tuple[int, int]]) -> None:
        for x, y in cells:
            if MASKS[mask](x, y):
                self.dark[y][x] = not self.dark[y][x]

    def penalty(self) -> int:
        """How hard the picture is to read; the mask with the lowest number is used."""
        rows = ["".join("1" if c else "0" for c in row) for row in self.dark]
        columns = ["".join(column) for column in zip(*rows, strict=True)]
        score = 0
        for line in rows + columns:
            run = 1
            for before, now in zip(line, line[1:] + " ", strict=True):
                if now == before:
                    run += 1
                else:
                    score += run - 2 if run >= 5 else 0
                    run = 1
            score += 40 * (line.count("10111010000") + line.count("00001011101"))
        for upper, lower in zip(rows, rows[1:], strict=False):
            score += 3 * sum(
                upper[i] == upper[i + 1] == lower[i] == lower[i + 1] for i in range(self.size - 1)
            )
        dark = sum(line.count("1") for line in rows)
        return score + abs(dark * 100 // (self.size * self.size) - 50) // 5 * 10


def matrix(text: str) -> list[list[bool]]:
    """True is a dark square."""
    payload = text.encode()
    for version in VERSIONS:
        header = 12 if version < 10 else 20
        if len(payload) * 8 + header <= data_capacity(version) * 8:
            break
    else:
        raise ValueError("too long for a QR code of this writer")
    grid = _Grid(version)
    cells = grid.data_cells()
    bits = "".join(f"{b:08b}" for b in _codewords(payload, version))
    for (x, y), bit in zip(cells, bits, strict=False):
        grid.dark[y][x] = bit == "1"
    scores = []
    for mask in range(8):
        grid.write_format(mask)
        grid.flip(mask, cells)
        scores.append(grid.penalty())
        grid.flip(mask, cells)
    best = scores.index(min(scores))
    grid.write_format(best)
    grid.flip(best, cells)
    return grid.dark


def svg_data_uri(text: str) -> str:
    """The code as an SVG picture, ready for <img src>, with the quiet border it needs."""
    dark = matrix(text)
    side = len(dark) + 8
    path = "".join(
        f"M{x + 4} {y + 4}h1v1h-1z"
        for y, row in enumerate(dark)
        for x, cell in enumerate(row)
        if cell
    )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {side} {side}" width="{side * 5}" '
        f'height="{side * 5}"><rect width="{side}" height="{side}" fill="#fff"/>'
        f'<path d="{path}" fill="#000"/></svg>'
    )
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
