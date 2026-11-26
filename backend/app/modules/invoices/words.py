"""Amounts in words (South Asian system: thousand, lakh, crore), like the website's invoice.

Phase: 4
"""

_ONES = [
    "",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def _below_100(n: int) -> str:
    if n < 20:
        return _ONES[n]
    tens = _TENS[n // 10]
    return f"{tens}-{_ONES[n % 10]}" if n % 10 else tens


def _below_1000(n: int) -> str:
    hundreds, rest = divmod(n, 100)
    parts = [f"{_ONES[hundreds]} hundred" if hundreds else "", _below_100(rest) if rest else ""]
    return " ".join(p for p in parts if p)


def whole_in_words(n: int) -> str:
    if n == 0:
        return "zero"
    parts: list[str] = []
    crore, lakh = n // 10_000_000, (n % 10_000_000) // 100_000
    thousand, rest = (n % 100_000) // 1000, n % 1000
    if crore:
        parts.append(f"{whole_in_words(crore)} crore")
    if lakh:
        parts.append(f"{_below_100(lakh)} lakh")
    if thousand:
        parts.append(f"{_below_100(thousand)} thousand")
    if rest:
        parts.append(_below_1000(rest))
    return " ".join(parts)


def amount_in_words(poisha: int) -> str:
    """121050 -> 'One thousand two hundred ten taka and fifty paisa only.'"""
    taka, paisa = divmod(abs(poisha), 100)
    words = f"{whole_in_words(taka)} taka"
    if paisa:
        words += f" and {whole_in_words(paisa)} paisa"
    return f"{words[0].upper()}{words[1:]} only."
