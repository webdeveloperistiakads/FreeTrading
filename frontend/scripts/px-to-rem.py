"""One-off: convert fixed px sizes to rem (1px hairlines, media queries, shadows and gradients stay px).
python scripts/px-to-rem.py   (run from frontend/)"""
import re, pathlib

ROOT = pathlib.Path("src")
PX = re.compile(r"(-?\d*\.?\d+)px")

def rem(m):
    n = float(m.group(1))
    if abs(n) <= 1:
        return m.group(0)
    v = n / 16
    s = ("%.4f" % v).rstrip("0").rstrip(".")
    return s + "rem"

CSS_PROPS = {
    "font-size", "width", "height", "min-width", "min-height", "max-width", "max-height", "padding", "padding-top", "padding-right",
    "padding-bottom", "padding-left", "padding-inline", "padding-block", "margin", "margin-top", "margin-right", "margin-bottom",
    "margin-left", "margin-inline", "margin-block", "gap", "row-gap", "column-gap", "top", "right", "bottom", "left", "inset",
    "border-radius", "border-top-left-radius", "border-top-right-radius", "border-bottom-left-radius", "border-bottom-right-radius",
    "flex-basis", "line-height", "grid-template-columns", "grid-template-rows", "transform", "translate", "text-indent",
}
DECL = re.compile(r"(?P<prop>--radius[\w-]*|[a-zA-Z-]+)(?P<sep>\s*:\s*)(?P<val>[^;{}]+)(?=[;}])")

def css(text):
    def sub(m):
        p = m.group("prop")
        if p in CSS_PROPS or p.startswith("--radius"):
            return p + m.group("sep") + PX.sub(rem, m.group("val"))
        return m.group(0)
    return DECL.sub(sub, text)

SKIP_PREFIX = ("max-", "min-", "shadow-", "drop-shadow-", "blur-", "border-", "ring-", "outline-", "bg-", "backdrop-", "mask-", "bg", "from-", "to-", "via-")
BR = re.compile(r"\[[^\]\s\"'`]+\]")

def tsx(text):
    def sub(m):
        pre = text[max(0, m.start() - 14):m.start()]
        # the utility name right before the bracket
        mm = re.search(r"([a-z-]*)$", pre)
        name = mm.group(1) if mm else ""
        if any(name.endswith(s) or name == s.rstrip("-") for s in SKIP_PREFIX) or "url(" in m.group(0):
            return m.group(0)
        return PX.sub(rem, m.group(0))
    out = BR.sub(sub, text)
    return out

ICON = re.compile(r"(\bsize=)\{(\d+)\}")
def icons(text):
    def sub(m):
        n = int(m.group(2))
        if n < 8 or n > 80:
            return m.group(0)
        v = ("%.4f" % (n / 16)).rstrip("0").rstrip(".")
        return f'{m.group(1)}"{v}rem"'
    return ICON.sub(sub, text)

changed = 0
for f in ROOT.rglob("*"):
    if f.suffix not in (".css", ".tsx") or "invoice" in str(f).lower() or "dev" in f.parts:
        continue
    s = f.read_text(encoding="utf8")
    n = css(s) if f.suffix == ".css" else icons(tsx(s))
    if n != s:
        f.write_text(n, encoding="utf8")
        changed += 1
print("changed", changed)
