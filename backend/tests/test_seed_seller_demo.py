"""The demo seller seed is for a development machine only.

Phase: seller center, real API check
"""

import pytest

from app.core.config import get_settings
from scripts import seed_seller_demo


@pytest.mark.parametrize("env", ["staging", "production"])
async def test_it_refuses_to_run_outside_development(
    monkeypatch: pytest.MonkeyPatch, env: str
) -> None:
    monkeypatch.setattr(get_settings(), "ENV", env)
    with pytest.raises(seed_seller_demo.Refusal, match="only runs when ENV is development"):
        await seed_seller_demo._main()


def test_the_demo_has_the_shape_the_screens_need() -> None:
    stocks = [stock for stock, _ in seed_seller_demo.STOCKS]
    statuses = [status for _, status in seed_seller_demo.STOCKS]
    assert len(stocks) == 8
    assert stocks.count(0) == 1  # one at zero
    assert sum(1 for n in stocks if 0 < n < 5) >= 2  # some low
    assert statuses.count("draft") == 1
    assert seed_seller_demo.OWNER_PHONE.startswith("+8801711")
