"""The Freya parcel label (templates/label/label.html), used when a courier gives no label of its
own, and the packing slip of an order (templates/label/packing_slip.html).

Phase: 5
"""

from pathlib import Path
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.core.barcode import barcode_bars
from app.core.company import get_company
from app.core.config import get_settings
from app.core.money import format_tk
from app.modules.invoices.render import fonts
from app.modules.orders.schemas import ParcelForShipping, SellerOrderDetail
from app.modules.sellers.schemas import PickupPoint
from app.modules.shipping.models import Shipment
from app.modules.shipping.schemas import COURIER_LABELS, ShipmentOut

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


def local_phone(phone: str) -> str:
    """+8801712345678 -> 01712345678; a hidden number keeps its dots."""
    return f"0{phone[4:]}" if phone.startswith("+880") else phone


def packing_slip_html(
    shop_name: str, order: SellerOrderDetail, shipment: ShipmentOut | None
) -> str:
    """Only what the shop already sees of its own order: the address hides the phone number
    unless the parcel is being handed to the courier."""
    live = shipment if shipment and shipment.status != "cancelled" else None
    courier = live.courier if live else order.courier_name
    bars, width = barcode_bars(order.number)
    placed = order.placed_at.astimezone(ZoneInfo(get_settings().TIMEZONE))
    return _env.get_template("packing_slip.html").render(
        company_name=get_company().name,
        shop_name=shop_name,
        o=order,
        placed=placed.strftime("%d %b %Y"),
        phone=local_phone(order.address.phone),
        courier=COURIER_LABELS.get(courier, courier) if courier else None,
        tracking=(live.tracking_code if live else None) or order.tracking_code,
        cancelled=order.status == "cancelled",
        collect=format_tk(order.cod_amount_poisha),
        quantity=sum(i.qty for i in order.items),
        bars=bars,
        bar_width=width,
        fonts=fonts(),
    )
