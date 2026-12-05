"""Admin phase 3: the rules of the private address, the allow-list entries and the visitor's
address. Pure.
"""

import re

import pytest

from app.core import admin_address as rules


@pytest.mark.parametrize("word", sorted(rules.BLOCKLIST))
def test_a_blocklisted_address_is_guessable(word: str) -> None:
    assert rules.guessable(word)
    assert not rules.usable(word, development=False)


@pytest.mark.parametrize(
    "path",
    [
        "staff-desk",
        "k3j9x2m8q4w7e1r5t6y0u2i",  # 23: one short
        "a" * 40,  # long, but not random
        "abababababababababababababababab",
        "adminq4w7e1r5t6y0u2i9o3p5a7s1d",  # built around a telling word
        "freyaq4w7e1r5t6y0u2i9o3p5a7s1d",
        "K3J9X2M8Q4W7E1R5T6Y0U2I9",
        "k3j9x2m8q4w7e1r5t6y0u2i-9",
        "k3j9x2m8q4w7e1r5t6y0u2i9/",
        "",
    ],
)
def test_weak_addresses_are_refused_outside_development(path: str) -> None:
    assert not rules.usable(path, development=False)


def test_a_random_address_is_accepted_and_development_keeps_its_own() -> None:
    assert rules.usable("k3j9x2m8q4w7e1r5t6y0u2i9", development=False)
    assert rules.usable(rules.DEVELOPMENT_PATH, development=True)
    assert not rules.usable("../x", development=True)


def test_new_addresses_are_32_random_letters_and_digits() -> None:
    made = {rules.new_path() for _ in range(200)}
    assert len(made) == 200
    assert all(re.fullmatch(r"[a-z0-9]{32}", p) and not rules.guessable(p) for p in made)


@pytest.mark.parametrize(
    ("typed", "kept"),
    [
        ("203.0.113.7", "203.0.113.7/32"),
        (" 203.0.113.77/24 ", "203.0.113.0/24"),
        ("2001:db8::1", "2001:db8::1/128"),
        ("2001:db8:1:2::9/64", "2001:db8:1:2::/64"),
    ],
)
def test_entries_that_are_accepted(typed: str, kept: str) -> None:
    assert str(rules.parse_entry(typed)) == kept


@pytest.mark.parametrize(
    "typed",
    [
        "0.0.0.0/0",
        "::/0",
        "0.0.0.0",  # noqa: S104
        "203.0.113.0/23",
        "10.0.0.0/8",
        "2001:db8::/63",
        "::ffff:203.0.113.7",
        "224.0.0.1",
        "fe80::1%eth0",
        "office",
        "203.0.113.7/33",
    ],
)
def test_entries_that_are_refused(typed: str) -> None:
    with pytest.raises(ValueError):
        rules.parse_entry(typed)


def test_covering() -> None:
    entries = ["203.0.113.0/24", "2001:db8:1:2::/64"]
    assert rules.covers(entries, "203.0.113.200")
    assert rules.covers(entries, "::ffff:203.0.113.200")
    assert rules.covers(entries, "2001:db8:1:2:ffff::1")
    assert not rules.covers(entries, "203.0.114.1")
    assert not rules.covers(entries, "unknown")
    assert not rules.covers(entries, None)
    assert not rules.covers([], "203.0.113.1")


def test_the_visitors_address() -> None:
    spoofed = ["203.0.113.7, 198.51.100.9"]  # the left one was typed by the visitor
    socket = "10.0.0.2"
    # no proxy setting: the header is nothing
    assert rules.visitor_address(spoofed, 0, socket) == socket
    assert rules.visitor_address(spoofed, 1, socket) == "198.51.100.9"
    assert rules.visitor_address(spoofed, 2, socket) == "203.0.113.7"
    assert rules.visitor_address(["203.0.113.7", "198.51.100.9"], 1, socket) == "198.51.100.9"
    assert rules.visitor_address(spoofed, 3, socket) is None
    assert rules.visitor_address([], 1, socket) is None
    assert rules.visitor_address(["not an address"], 1, socket) is None
