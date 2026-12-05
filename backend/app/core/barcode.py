"""Code 128 barcodes as SVG-friendly bar runs (invoices and parcel labels).

Phase: 4
"""

import barcode


def barcode_bars(text: str) -> tuple[list[tuple[int, int]], int]:
    """Code 128 bars as (x, width) runs, and the total width in modules."""
    modules: str = barcode.get_barcode_class("code128")(text).build()[0]
    bars: list[tuple[int, int]] = []
    x = 0
    while x < len(modules):
        end = x
        while end < len(modules) and modules[end] == modules[x]:
            end += 1
        if modules[x] == "1":
            bars.append((x, end - x))
        x = end
    return bars, len(modules)
