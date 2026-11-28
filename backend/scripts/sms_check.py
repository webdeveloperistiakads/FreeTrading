"""Send ONE real test text through the configured gateway. The owner runs this.

    uv run python -m scripts.sms_check --to 01XXXXXXXXX --yes
    uv run python -m scripts.sms_check --to 01XXXXXXXXX --yes --fallback

It costs one SMS credit. It refuses to run with the fake provider and without --yes. It does not
retry and does not switch to the fallback, so you see exactly what one gateway answers.

Phase: 9
"""

import argparse
import asyncio
import sys
import uuid

from app.core.company import get_company
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.phone import mask_phone, normalize_phone
from app.integrations.sms import get_sms_provider
from app.integrations.sms.base import SmsError

TEXT = "{company} test message. If you can read this, SMS sending works."


async def check(to: str, *, yes: bool, fallback: bool) -> tuple[int, str]:
    """(exit code, what to print)."""
    settings = get_settings()
    name = settings.SMS_FALLBACK_PROVIDER if fallback else settings.SMS_PROVIDER
    if name in ("", "fake"):
        setting = "SMS_FALLBACK_PROVIDER" if fallback else "SMS_PROVIDER"
        return 2, f"Refused: {setting} is not a real gateway. See docs/sms-setup.md."
    phone = normalize_phone(to)
    if phone is None:
        return 2, "Refused: --to must be a Bangladesh mobile number, for example 01XXXXXXXXX."
    if not yes:
        return 2, (
            f"Refused: this sends a real SMS to {mask_phone(phone)} and costs credit. "
            "Add --yes to send it."
        )
    try:
        message_id = await get_sms_provider(name).send(
            phone, TEXT.format(company=get_company().name), uuid.uuid4().hex
        )
    except SmsError as exc:
        return 1, f"NOT sent: {exc.reason}"
    return 0, (
        f"The gateway accepted the text to {mask_phone(phone)}. "
        f"Message id: {message_id or 'none given'}. Now check the phone."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Send one real test SMS.")
    parser.add_argument("--to", required=True, help="01XXXXXXXXX")
    parser.add_argument("--yes", action="store_true", help="really send it")
    parser.add_argument("--fallback", action="store_true", help="test the fallback gateway")
    args = parser.parse_args(argv)
    configure_logging()
    code, line = asyncio.run(check(args.to, yes=args.yes, fallback=args.fallback))
    print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
