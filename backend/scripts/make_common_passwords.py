"""Writes app/core/data/common_passwords.txt: the passwords staff may not choose.

    uv run python -m scripts.make_common_passwords

Staff passwords need 12 characters or more, so the list holds the guessable passwords of that
length: common words, names and keyboard runs with the endings people add. It is built here, not
copied from a list of leaked passwords. A bigger list can be put in the same file, one per line.

Phase: admin 2
"""

from pathlib import Path

TARGET = Path(__file__).resolve().parents[1] / "app" / "core" / "data" / "common_passwords.txt"
MIN_LENGTH = 12

WORDS = """password passw0rd p@ssword p@ssw0rd admin administrator welcome letmein iloveyou
qwerty qwertyuiop asdfghjkl zxcvbnm 1q2w3e4r 1qaz2wsx abcdefgh abcd1234 monkey dragon football
cricket baseball basketball superman batman princess sunshine shadow master freedom whatever
trustno1 starwars computer internet security changeme default temporary secret mypassword
newpassword mustchange login access system server manager office business company store shop
online shopping bangladesh dhaka chittagong chattogram sylhet rajshahi khulna barisal rangpur
mymensingh comilla amarsonar bangla joybangla tiger bdtiger freya freyatrading freyatradingbd
trading pharmacy pharmacist medicine finance support operations coadmin owner staff team
muhammad mohammad mohammed ahmed hossain hasan rahman islam akter begum sultana nusrat sadia
fatima ayesha karim rahim kamal jamal sakib shakib tamim mushfiq liton imran arif asif nafis
istiak rafi tanvir sabbir rakib sohel rana mithu shanto bappy january february march april
june july august september october november december monday friday saturday sunday summer winter
spring autumn flower rainbow butterfly chocolate cookie banana orange mango jackfruit michael
jennifer jordan hunter charlie andrew thomas robert daniel jessica ashley loveyou lovely
sweetheart forever family mother father brother sister amma abba bismillah alhamdulillah
inshallah mashallah allahuakbar""".split()

ENDINGS = (
    "", "1", "12", "123", "1234", "12345", "123456", "1234567", "12345678", "123456789",
    "1234567890", "!", "!!", "!@#", "@123", "@1234", "#123", ".123", "_123", "123!", "1234!",
    "0000", "1111", "2020", "2021", "2022", "2023", "2024", "2025", "2026", "2027", "@2024",
    "@2025", "@2026", "@2027", "2025!", "2026!", "786", "007", "999", "321", "4321", "654321",
    "01", "1971", "@bd", "bd123", "pass", "123456789!",
)  # fmt: skip

RUNS = ("1234567890", "0987654321", "qwertyuiop", "asdfghjkl;'", "abcdefghijklmnopqrstuvwxyz")


def passwords() -> list[str]:
    found: set[str] = set()
    for word in WORDS:
        for base in (word, word + word):
            for ending in ENDINGS:
                found.add(base + ending)
    for run in RUNS:
        doubled = run * 3
        for start in range(len(run)):
            for length in range(MIN_LENGTH, 21):
                found.add(doubled[start : start + length])
    for digit in "0123456789abcxyz":
        for length in range(MIN_LENGTH, 21):
            found.add(digit * length)
    for pair in range(100):
        found.add((f"{pair:02d}" * 10)[:12])
    return sorted(p.lower() for p in found if len(p) >= MIN_LENGTH)


def main() -> None:
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    found = passwords()
    TARGET.write_text("\n".join(found) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(found)} passwords written to {TARGET.name}")


if __name__ == "__main__":
    main()
