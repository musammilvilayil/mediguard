"""Writes datasets/rare_medicines/official_sites.csv: the manufacturer's own website of a product.

    python datasets/build_official_sites.py

An address is a guess (brand.com) until the page itself answers and names the brand, the active
ingredient and the company. What does not pass is left out. The links lead to pages for the US.
"""

import csv
import datetime
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from build_rare_medicines import AGENT, MEDICINES, text_of

FOLDER = Path(__file__).resolve().parent / "rare_medicines"
GENERAL = {"pharma", "pharmaceuticals", "therapeutics", "limited", "europe", "group", "bristol"}
# The company in the approval is often an older name of the one that runs the website.
ALSO = {
    "genentech": "roche genentech",
    "genzyme": "sanofi genzyme",
    "alexion": "alexion astrazeneca",
    "actelion": "actelion janssen johnson",
    "shire": "shire takeda",
    "greenwich": "jazz greenwich",
    "zogenix": "ucb zogenix",
    "celgene": "celgene bristol squibb",
}


def company_words(holders: str) -> set[str]:
    words = {w for w in re.findall(r"[a-z]{4,}", holders.lower()) if w not in GENERAL}
    for word in list(words):
        words |= set(ALSO.get(word, "").split())
    return words


def look(entry, holders: dict[str, str]) -> dict | None:
    generic, _, brand, _ = entry
    try:
        answer = requests.get(
            f"https://www.{brand.split()[0].lower()}.com/", headers=AGENT, timeout=20
        )
    except requests.RequestException:
        return None
    text = text_of(re.sub(r"(?is)<(script|style).*?</\1>", " ", answer.text)).lower()
    names = brand.split()[0].lower() in text and generic.split()[0].lower() in text
    companies = sorted(w for w in company_words(holders.get(generic, "")) if w in text)
    if answer.status_code != 200 or not names or not companies:
        return None
    return {
        "generic_name": generic,
        "official_site": answer.url.split("?")[0],
        "source_code": "MAKER",
        "source_url": answer.url.split("?")[0],
        "last_verified": datetime.date.today().isoformat(),
    }


def main() -> None:
    holders: dict[str, str] = {}
    with (FOLDER / "rare_country_status.csv").open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            name = row["generic_name"]
            holders[name] = f"{holders.get(name, '')} {row['authorisation_holder']}"
    with ThreadPoolExecutor(8) as pool:
        rows = [r for r in pool.map(lambda m: look(m, holders), MEDICINES) if r]
    with (FOLDER / "official_sites.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), "of", len(MEDICINES))


if __name__ == "__main__":
    main()
