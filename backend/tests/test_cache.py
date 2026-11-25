from pydantic import BaseModel

from app.core.cache import cache_key, cached, delete_prefix, get_json, set_json


async def test_set_get_and_delete_prefix() -> None:
    await set_json("t:a", {"x": 1}, 60)
    await set_json("t:b", [1, 2], 60)
    await set_json("other:c", 3, 60)
    assert await get_json("t:a") == {"x": 1}
    assert await delete_prefix("t:") == 2
    assert await get_json("t:a") is None
    assert await get_json("other:c") == 3


def test_cache_key() -> None:
    assert cache_key("locations", "districts", 5) == "locations:districts:5"


class Item(BaseModel):
    name: str


async def test_cached_decorator_calls_once_and_rebuilds_models() -> None:
    calls: list[int] = []

    @cached(60, lambda n: f"t:items:{n}")
    async def load(n: int) -> list[Item]:
        calls.append(n)
        return [Item(name=f"item-{n}")]

    first = await load(1)
    second = await load(1)
    await load(2)
    assert first == second == [Item(name="item-1")]
    assert isinstance(second[0], Item)
    assert calls == [1, 2]
