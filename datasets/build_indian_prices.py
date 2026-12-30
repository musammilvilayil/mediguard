"""Picks the Indian products and prices for datasets/ from two official price lists.

    python datasets/build_indian_prices.py

NPPA (Pharma Sahi Daam) gives the MRP that companies report for their brands, and the ceiling price
of a formulation. Jan Aushadhi gives the MRP of its own generics. Both ask for permission before
their lists are copied, so only single prices are quoted here, each with its source and its month.
An admin can import a full list once there is permission for it.

The answers of the NPPA search are expected in ~/.mediguard/datasets/raw/nppa, one file for each
active ingredient. The choice is by rule, so that no brand is favoured: one pack for each company,
spread evenly from the 5th to the 95th percentile of the price for one unit, and the brands in
KNOWN, which people are likely to have at home.
"""

import csv
import datetime
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RAW = Path.home() / ".mediguard" / "datasets" / "raw" / "nppa"
OUT = REPO / "datasets"
FACTS = REPO / "datasets" / "medicine_prices" / "janaushadhi_facts.csv"
TODAY = datetime.date.today().isoformat()
SPREAD = 6
# An inhaler counts as its metered doses: that is what its ceiling price is for.
UNITS = {"TABLET": "tablet", "CAPSULE": "capsule", "MDI": "dose"}

NPPA_URL = "https://nppaipdms.gov.in/NPPA/PharmaSahiDaam/searchMedicine"
PMBI_URL = "https://janaushadhi.gov.in/product-portfolio/product-mrp-list"
PMBI = "Pharmaceuticals & Medical Devices Bureau of India (Jan Aushadhi)"

CONVENTIONAL, GASTRO = "Conventional", "Gastro-resistant"
# slug, file of the NPPA answers, its composition text, ingredients, form, strength, release
FORMULATIONS = [
    ("paracetamol-500", "PARACETAMOL", "PARACETAMOL TABLET 500 MG", "Paracetamol:500 mg", "Tablet", "500 mg", CONVENTIONAL),
    ("paracetamol-650", "PARACETAMOL", "PARACETAMOL TABLET 650 MG", "Paracetamol:650 mg", "Tablet", "650 mg", CONVENTIONAL),
    ("amoxicillin-250", None, "", "Amoxicillin:250 mg", "Capsule", "250 mg", CONVENTIONAL),
    ("amoxicillin-500", None, "", "Amoxicillin:500 mg", "Capsule", "500 mg", CONVENTIONAL),
    ("ibuprofen-400", "IBUPROFEN", "IBUPROFEN TABLET 400 MG", "Ibuprofen:400 mg", "Tablet", "400 mg", CONVENTIONAL),
    ("omeprazole-20", "OMEPRAZOLE", "OMEPRAZOLE CAPSULE 20 MG", "Omeprazole:20 mg", "Capsule", "20 mg", GASTRO),
    ("metformin-500", "METFORMIN", "METFORMIN TABLET 500 MG", "Metformin hydrochloride:500 mg", "Tablet", "500 mg", CONVENTIONAL),
    ("cetirizine-10", "CETIRIZINE", "CETIRIZINE TABLET 10 MG", "Cetirizine hydrochloride:10 mg", "Tablet", "10 mg", CONVENTIONAL),
    ("amlodipine-5", "AMLODIPINE", "AMLODIPINE TABLET 5 MG", "Amlodipine:5 mg", "Tablet", "5 mg", CONVENTIONAL),
    ("atorvastatin-10", "ATORVASTATIN", "ATORVASTATIN TABLET 10 MG", "Atorvastatin:10 mg", "Tablet", "10 mg", CONVENTIONAL),
    ("azithromycin-500", "AZITHROMYCIN", "AZITHROMYCIN TABLET 500 MG", "Azithromycin:500 mg", "Tablet", "500 mg", CONVENTIONAL),
    ("losartan-50", "LOSARTAN", "LOSARTAN TABLET 50 MG", "Losartan potassium:50 mg", "Tablet", "50 mg", CONVENTIONAL),
    ("levofloxacin-500", "LEVOFLOXACIN", "LEVOFLOXACIN TABLET 500 MG", "Levofloxacin:500 mg", "Tablet", "500 mg", CONVENTIONAL),
    ("atenolol-50", "ATENOLOL", "ATENOLOL TABLET 50 MG", "Atenolol:50 mg", "Tablet", "50 mg", CONVENTIONAL),
    ("clarithromycin-250", "CLARITHROMYCIN", "CLARITHROMYCIN TABLET 250 MG", "Clarithromycin:250 mg", "Tablet", "250 mg", CONVENTIONAL),
    ("clopidogrel-75", "CLOPIDOGREL", "CLOPIDOGREL TABLET 75 MG", "Clopidogrel:75 mg", "Tablet", "75 mg", CONVENTIONAL),
    ("pantoprazole-40", "PANTOPRAZOLE", "PANTOPRAZOLE TABLET 40 MG", "Pantoprazole:40 mg", "Tablet", "40 mg", GASTRO),
    ("telmisartan-40", "TELMISARTAN", "TELMISARTAN TABLET 40 MG", "Telmisartan:40 mg", "Tablet", "40 mg", CONVENTIONAL),
    ("aceclofenac-paracetamol", "ACECLOFENAC_PARACETAMOL", "ACECLOFENAC + PARACETAMOL TABLET 100/325 MG", "Aceclofenac:100 mg;Paracetamol:325 mg", "Tablet", "100 mg + 325 mg", CONVENTIONAL),
    ("salbutamol-100", "SALBUTAMOL", "SALBUTAMOL INHALER 100 MCG", "Salbutamol:100 mcg", "Inhaler", "100 mcg", CONVENTIONAL),
]  # fmt: skip
KNOWN = (
    "DOLO 650", "DOLO 500", "CROCIN ADVANCE 500", "CROCIN 650", "CALPOL 500", "CALPOL 650",
    "BRUFEN 400", "OMEZ 20", "GLYCOMET 500", "CETZINE 10", "OKACET 10", "AMLONG 5", "ATORVA 10",
    "AZITHRAL 500", "LOSAR 50", "TATEN 50", "ATEN 50", "CLARIBID 250", "CLOPILET 75", "PANTOCID 40",
    "PAN 40", "TELMA 40", "ZERODOL P", "ZERODOL-P", "ASTHALIN 100", "LEVOFLOX 500",
)  # fmt: skip
# Words in a product name that mean another release, another form or more ingredients.
OTHER = re.compile(
    r"\b(SR|ER|XR|CR|PR|MR|XL|OD|DT|MD|DS|PLUS|COLD|FLU|FORTE|COMBI|KIT|LS|LB|AM|AT|CV|D|H|T|AF|DC|"
    r"RESPULES|ROTACAP\w*|SUSPENSION|SYRUP|DROPS|INFUSION|INJECTION)\b"
)


def brand_of(sku: str) -> str | None:
    """ "DOLO 650 MG TABLET 15" becomes "Dolo 650". None if the name is not clear."""
    found = re.match(
        r"^([A-Z][A-Z .&'-]{2,30}?)[ -]*(\d+(?:\.\d+)?(?:/\d+)?)? ?(?:MG|MCG)? ?"
        r"(?:TABLET|CAPSULE|INHALER)S?\b",
        sku,
    )
    if not found or OTHER.search(sku) or "(" in sku:
        return None
    name = " ".join(word.capitalize() for word in found[1].replace("-", " ").split())
    return f"{name} {found[2]}" if found[2] else name


def company(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip().title()
    return re.sub(r"\b(Pvt|Ltd|Llp|Usv|Fdc|Rpg)\b", lambda m: m[1].upper() if len(m[1]) == 3 and m[1] not in ("Pvt", "Ltd") else m[1], text)  # fmt: skip


def candidates(file: str, composition: str) -> list[dict]:
    rows, seen = [], set()
    for item in json.loads((RAW / f"{file}.json").read_text(encoding="utf-8")):
        pack = re.match(r"^(\d+) (TABLET|CAPSULE|MDI)", item["packSize"])
        name = brand_of(item["skuName"])
        if item["composition"].strip() != composition or not name or not pack:
            continue
        if not (3 <= int(pack[1]) <= 30 or file == "SALBUTAMOL"):
            continue  # hospital packs are not what people compare
        if (name, item["company"]) in seen:
            continue
        seen.add((name, item["company"]))
        rows.append(item | {"name": name, "units": int(pack[1]), "unit": UNITS[pack[2]]})
    return sorted(rows, key=lambda r: (float(r["mrp"]) / r["units"], r["name"]))


def choose(rows: list[dict]) -> list[dict]:
    known = [r for r in rows if r["name"].upper() in KNOWN][:3]
    companies = {r["company"] for r in known}
    rest = []
    for item in rows[len(rows) // 20 : len(rows) - len(rows) // 20]:
        if item["company"] not in companies:
            companies.add(item["company"])
            rest.append(item)
    if len(rest) > SPREAD:
        rest = [rest[round(i * (len(rest) - 1) / (SPREAD - 1))] for i in range(SPREAD)]
    return known + rest


def main() -> None:
    products, ceilings = [], []
    with FACTS.open(encoding="utf-8", newline="") as file:
        generics = list(csv.DictReader(file))
    for slug, file, composition, ingredients, form, strength, release in FORMULATIONS:
        base = {
            "generic_name": " and ".join(part.split(":")[0] for part in ingredients.split(";")),
            "ingredients": ingredients,
            "dosage_form": form,
            "strength": strength,
            "route": "Inhalation" if form == "Inhaler" else "Oral",
            "release_type": release,
        }
        for item in generics:
            if item["formulation"] == slug:
                products.append(
                    {"medicine_name": item["product"], "brand_name": "Jan Aushadhi", **base}
                    | {
                        "manufacturer": PMBI,
                        "pack_size": item["pack_size"],
                        "units_per_pack": item["units"],
                        "unit_name": item["unit"],
                        "mrp": item["mrp"],
                        "source_code": "PMBJP",
                        "source_url": PMBI_URL,
                        "source_reference": f"Drug code {item['drug_code']}",
                        "effective_date": TODAY,
                    }
                )
        if not file:
            continue
        rows = candidates(file, composition)
        for item in choose(rows):
            month = datetime.datetime.strptime(item["yearMonth"], "%b-%Y").date()
            products.append(
                {
                    "medicine_name": item["name"],
                    "brand_name": re.sub(r" [\d./]+$", "", item["name"]),
                    **base,
                }
                | {
                    "manufacturer": company(item["company"]),
                    "pack_size": f"{item['units']} {item['unit']}{'s' if item['units'] > 1 else ''}",
                    "units_per_pack": item["units"],
                    "unit_name": item["unit"],
                    "mrp": item["mrp"],
                    "source_code": "NPPA",
                    "source_url": NPPA_URL,
                    "source_reference": item["skuName"],
                    "effective_date": month.isoformat(),
                }
            )
        limits = {(r["ceilingPrice"], r["yearMonth"]) for r in rows if float(r["ceilingPrice"]) > 0}
        if len(limits) == 1:
            price, month = limits.pop()
            ceilings.append(
                base
                | {
                    "formulation": composition,
                    "price": price,
                    "unit_name": "dose" if form == "Inhaler" else form.lower(),
                    "source_code": "NPPA",
                    "source_url": NPPA_URL,
                    "effective_date": datetime.datetime.strptime(month, "%b-%Y").date().isoformat(),
                    "last_verified": TODAY,
                }
            )
        else:
            print("  no single ceiling price:", slug, limits)
        print(slug, len(rows), "candidates")
    for name, rows in (("indian_products", products), ("ceiling_prices", ceilings)):
        folder = "medicine_prices" if name == "ceiling_prices" else "medicine_reference"
        with (OUT / folder / f"{name}.csv").open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, rows[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        print(name, len(rows))


if __name__ == "__main__":
    main()
