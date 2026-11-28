"""The Freya parcel label (templates/label/label.html), used when a courier gives no label of its
own.

Phase: 5
"""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.core.company import get_company
from app.core.money import format_tk
from app.modules.orders.schemas import ParcelForShipping
from app.modules.sellers.schemas import PickupPoint
from app.modules.shipping.models import Shipment
from app.modules.shipping.schemas import COURIER_LABELS

TEMPLATES = Path(__file__).resolve().parents[2] / "templates" / "label"

_env = Environment(
    loader=FileSystemLoader(TEMPLATES),
    autoescape=select_autoescape(["html"]),
    trim_blocks=True,
    lstrip_blocks=True,
)


def label_html(
    courier: str,
    tracking: str,
    parcel: ParcelForShipping,
    pickup: PickupPoint | None,
    shipment: Shipment,
    bars: list[tuple[int, int]],
    bar_width: int,
) -> str:
    return _env.get_template("label.html").render(
        company_name=get_company().name,
        courier=COURIER_LABELS.get(courier, courier),
        tracking=tracking,
        parcel=parcel,
        pickup=pickup,
        weight_kg=f"{shipment.weight_grams / 1000:.2f}",
        note=shipment.note,
        collect=format_tk(shipment.cod_amount_poisha),
        bars=bars,
        bar_width=bar_width,
    )
