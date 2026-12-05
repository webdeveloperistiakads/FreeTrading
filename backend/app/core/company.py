"""Who the company is: one settings object, read from the environment (COMPANY_*, VAT_*).

Used by the invoice, the footer pages, the texts and emails, and GET /site-info. An empty value
hides the line it belongs to; nothing is ever invented.

Texts may hold tokens such as {COMPANY_HOTLINE}. fill() puts the values in and removes whatever
needs a value that is not set. frontend/src/lib/company-tokens.ts follows the same rules.

Phase: 9
"""

import re
from functools import lru_cache
from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import get_settings

BRAND = "Freya Trading"

TOKEN_NAMES = (
    "COMPANY_NAME",
    "COMPANY_LEGAL_NAME",
    "COMPANY_ADDRESS",
    "COMPANY_HOTLINE",
    "COMPANY_WHATSAPP",
    "COMPANY_SUPPORT_EMAIL",
    "COMPANY_SELLER_EMAIL",
    "COMPANY_PRIVACY_EMAIL",
    "COMPANY_DBID",
    "COMPANY_TRADE_LICENCE",
    "COMPANY_TIN",
    "COMPANY_BIN",
    # not a company detail: the commission of app/core/commission.py, as "10"
    "COMMISSION_PERCENT",
)
# The bracket placeholders used before, which an admin may still have in a page.
OLD_PLACEHOLDERS = {
    "[HOTLINE]": "COMPANY_HOTLINE",
    "[WHATSAPP NUMBER]": "COMPANY_WHATSAPP",
    "[SUPPORT EMAIL]": "COMPANY_SUPPORT_EMAIL",
    "[SELLER EMAIL]": "COMPANY_SELLER_EMAIL",
    "[PRIVACY EMAIL]": "COMPANY_PRIVACY_EMAIL",
    "[OFFICE ADDRESS]": "COMPANY_ADDRESS",
    "[DBID NUMBER]": "COMPANY_DBID",
}
_TOKEN = re.compile(
    "|".join([r"\{(?:" + "|".join(TOKEN_NAMES) + r")\}", *(re.escape(p) for p in OLD_PLACEHOLDERS)])
)


class CompanySettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    COMPANY_NAME: str = BRAND  # the name customers see (texts, emails, invoice)
    COMPANY_LEGAL_NAME: str = ""
    COMPANY_ADDRESS: str = ""
    COMPANY_HOTLINE: str = ""
    COMPANY_WHATSAPP: str = ""
    COMPANY_SUPPORT_EMAIL: str = ""
    COMPANY_SELLER_EMAIL: str = ""
    COMPANY_PRIVACY_EMAIL: str = ""
    COMPANY_DBID: str = ""
    COMPANY_TRADE_LICENCE: str = ""
    COMPANY_TIN: str = ""
    COMPANY_BIN: str = ""  # VAT registration number, optional
    VAT_ENABLED: bool = False
    VAT_RATE_BPS: int = Field(default=1500, ge=0, le=10_000)  # 1500 = 15 percent

    @field_validator(*(n for n in TOKEN_NAMES if n.startswith("COMPANY_")))
    @classmethod
    def _one_line(cls, value: str) -> str:
        return " ".join(value.split())

    @field_validator("VAT_ENABLED", "VAT_RATE_BPS", mode="before")
    @classmethod
    def _empty_means_default(cls, value: object, info: Any) -> object:
        if value == "":
            return cls.model_fields[info.field_name].default
        return value

    @property
    def name(self) -> str:
        return self.COMPANY_NAME or BRAND

    def value(self, setting: str) -> str:
        if setting == "COMMISSION_PERCENT":
            return f"{get_settings().COMMISSION_RATE_BPS / 100:g}"
        return self.name if setting == "COMPANY_NAME" else str(getattr(self, setting))


@lru_cache
def get_company() -> CompanySettings:
    return CompanySettings()


def vat_included(total_poisha: int, rate_bps: int) -> int:
    """The VAT inside a price that already includes it, rounded half up, in whole poisha.

    115.00 at 15 percent holds 15.00."""
    divisor = 10_000 + rate_bps
    return (total_poisha * rate_bps * 2 + divisor) // (2 * divisor)


def _fill(value: Any, company: CompanySettings) -> tuple[Any, bool]:
    """(value with the tokens filled in, True when something it needs is not set)."""
    if isinstance(value, str):
        lost = False

        def put(match: re.Match[str]) -> str:
            nonlocal lost
            found = match.group(0)
            filled = company.value(OLD_PLACEHOLDERS.get(found, found.strip("{}")))
            lost = lost or not filled
            return filled

        return _TOKEN.sub(put, value), lost
    if isinstance(value, dict):
        kept, lost = {}, False
        for key, item in value.items():
            filled, missing = _fill(item, company)
            lost = lost or missing
            if not missing:
                kept[key] = filled
        return kept, lost
    if isinstance(value, list):
        items = [filled for filled, missing in (_fill(i, company) for i in value) if not missing]
        # a list that held something and has nothing left takes its heading with it
        return items, bool(value) and not items
    return value, False


def fill(value: Any, company: CompanySettings | None = None) -> Any:
    """Fill the tokens in a text or a page body. A line, card, block or section that needs an
    empty value is left out. A lone text that needs one becomes ""."""
    filled, lost = _fill(value, company or get_company())
    return "" if lost and isinstance(value, str) else filled
