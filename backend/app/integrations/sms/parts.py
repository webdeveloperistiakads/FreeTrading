"""How many SMS parts a text costs.

A text that only uses the GSM 03.38 alphabet (plain English) fits 160 characters in one SMS.
Anything else (Bangla, the taka sign, curly quotes, emoji) is sent as UCS-2: 70 in one SMS.
A longer text is split, and every part then loses a few characters to the header that joins them:
153 and 67.

Phase: 9
"""

GSM_BASIC = frozenset(
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
    "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
)
GSM_EXTENDED = frozenset("^{}\\[~]|€\f")  # each costs two characters


def sms_parts(text: str) -> int:
    if all(c in GSM_BASIC or c in GSM_EXTENDED for c in text):
        sizes = [2 if c in GSM_EXTENDED else 1 for c in text]
        single, joined = 160, 153
    else:
        sizes = [len(c.encode("utf-16-be")) // 2 for c in text]  # emoji cost two
        single, joined = 70, 67
    if sum(sizes) <= single:
        return 1
    parts, used = 1, 0
    for size in sizes:  # a two unit character is never cut between two parts
        if used + size > joined:
            parts, used = parts + 1, 0
        used += size
    return parts
