"""Writes datasets/medicine_reference/medicine_information.csv from the label texts of the US regulator.

    python datasets/build_medicine_information.py

The labels come from openFDA, which places them in the public domain (CC0 1.0). They are shortened
at the end of a sentence and never reworded. A US label can differ from the Indian one, so every
row says which country it is for and links to the full text. An ingredient without a US label gets
no row: the application then says that there is no verified information.

Run datasets/build_rare_medicines.py first. The labels of the rare-disease medicines come from it.
"""

import csv
import datetime
import json
import re

from build_rare_medicines import (
    CACHE,
    DAILYMED,
    MEDICINES,
    OUT,
    cached,
    fda,
    shorten,
    text_of,
)

TODAY = datetime.date.today().isoformat()
# name in this application, name on US labels, route, brand to prefer (the original product)
INGREDIENTS = [
    ("Paracetamol", "ACETAMINOPHEN", "ORAL"),
    ("Amoxicillin", "AMOXICILLIN", "ORAL"),
    ("Ibuprofen", "IBUPROFEN", "ORAL"),
    ("Omeprazole", "OMEPRAZOLE", "ORAL"),
    ("Metformin hydrochloride", "METFORMIN HYDROCHLORIDE", "ORAL"),
    ("Cetirizine hydrochloride", "CETIRIZINE HYDROCHLORIDE", "ORAL"),
    ("Amlodipine", "AMLODIPINE BESYLATE", "ORAL"),
    ("Atorvastatin", "ATORVASTATIN CALCIUM", "ORAL"),
    ("Azithromycin", "AZITHROMYCIN", "ORAL"),
    ("Losartan potassium", "LOSARTAN POTASSIUM", "ORAL"),
    ("Levofloxacin", "LEVOFLOXACIN", "ORAL"),
    ("Atenolol", "ATENOLOL", "ORAL"),
    ("Clarithromycin", "CLARITHROMYCIN", "ORAL"),
    ("Clopidogrel", "CLOPIDOGREL BISULFATE", "ORAL"),
    ("Pantoprazole", "PANTOPRAZOLE SODIUM", "ORAL"),
    ("Telmisartan", "TELMISARTAN", "ORAL"),
    ("Salbutamol", "ALBUTEROL SULFATE", "RESPIRATORY (INHALATION)"),
    ("Dextromethorphan hydrobromide", "DEXTROMETHORPHAN HYDROBROMIDE", "ORAL"),
    ("Hydrocortisone", "HYDROCORTISONE", "TOPICAL"),
]
# field of this application, sections of the label in order of preference, longest text
FIELDS = {
    "uses": (("indications_and_usage", "purpose"), 800),
    "mechanism": (("mechanism_of_action", "clinical_pharmacology"), 600),
    "side_effects": (("adverse_reactions", "stop_use"), 700),
    "precautions": (("warnings_and_cautions", "warnings", "ask_doctor", "precautions"), 800),
    "contraindications": (("contraindications", "do_not_use"), 600),
    "interactions": (("drug_interactions", "ask_doctor_or_pharmacist"), 800),
    "storage": (("storage_and_handling", "how_supplied"), 350),
}
HEADING = re.compile(
    r"^(\d+(\.\d+)?\s+)?(indications (and|&) usage|uses?|mechanism of action|adverse reactions|"
    r"warnings and precautions|warnings( and cautions)?|precautions|contraindications|"
    r"(clinically significant )?drug interactions|clinical pharmacology|"
    r"storage and handling|how supplied(/storage and handling)?)\b\s*:?\s*",
    re.IGNORECASE,
)


def clean(text: str) -> str:
    text = HEADING.sub("", HEADING.sub("", text_of(text)))
    text = re.sub(r"\[\s*see [^\]]*\]", "", text, flags=re.I)  # points into the full label
    text = re.sub(r"\(\s*(see\s*)?[\d., ]+\)", "", text)
    return re.sub(r"\s+([.,;:])", r"\1", re.sub(r"\s+", " ", text)).strip()


def side_effects(text: str) -> str:
    """The sentences that name the common side effects, if the label has them."""
    common = [
        s
        for s in re.split(r"(?<=[.])\s+(?=[A-Z])", text)
        if re.search(r"\b(most (common|frequent)|common(ly)? (reported )?(adverse|side))", s, re.I)
        and len(s) > 60
    ]
    return " ".join(dict.fromkeys(common)) or text


def storage(text: str) -> str:
    found = re.search(r"(Store|Keep|Refrigerate|Protect)\b.*", text)
    return found[0] if found else ""


def fields_of(label: dict) -> dict:
    values = {}
    for field, (sections, limit) in FIELDS.items():
        text = next((clean(" ".join(label[s])) for s in sections if label.get(s)), "")
        if field == "side_effects":
            text = side_effects(text)
        elif field == "storage":
            text = storage(text)
        values[field] = shorten(text, limit) if len(text) > 15 else ""
    return values


def best(labels: list[dict], name: str) -> dict | None:
    """The label with one active ingredient and the most sections; the newest of them."""
    alone = [
        label
        for label in labels
        if {n.upper() for n in label["openfda"].get("generic_name", [])} == {name}
        and len(label["openfda"].get("substance_name", [])) == 1
    ]
    rated = sorted(
        alone,
        key=lambda label: (
            sum(bool(value) for value in fields_of(label).values()),
            "Prescription" in "".join(label["openfda"].get("product_type", [])).title(),
            label["effective_time"],
        ),
    )
    return rated[-1] if rated else None


def row(kind: str, name: str, label: dict) -> dict:
    product = label["openfda"].get("product_type", [""])[0]
    changed = datetime.datetime.strptime(label["effective_time"], "%Y%m%d").date()
    return {
        "kind": kind,
        "name": name,
        "basis": "APPROVED_LABEL",
        "jurisdiction": "United States",
        "classification": (
            "Prescription only" if "PRESCRIPTION" in product else "Sold without a prescription"
        ),
        **fields_of(label),
        "source_code": "OPENFDA",
        "source_url": DAILYMED.format(label["set_id"]),
        "source_reference": f"{label['openfda'].get('brand_name', [name])[0].title()}, "
        f"{label['openfda'].get('manufacturer_name', [''])[0].strip()}",
        "source_updated": changed.isoformat(),
        "last_verified": TODAY,
    }


def main() -> None:
    rows = []
    for name, american, route in INGREDIENTS:
        labels = cached(
            f"labels of {american}",
            lambda american=american, route=route: fda(
                "label",
                f'openfda.generic_name.exact:"{american}" AND openfda.route.exact:"{route}"',
            ),
        )
        label = best(labels, american)
        if label is None:
            print("no label with one ingredient:", name, len(labels))
            continue
        rows.append(row("INGREDIENT", name, label))
    for generic, _, brand, _ in MEDICINES:
        path = CACHE / f"label-{re.sub(r'[^A-Za-z0-9]+', '-', brand)}.json"
        word = generic.split()[0].lower()
        labels = [
            label
            for label in json.loads(path.read_text(encoding="utf-8"))
            if any(word in text.lower() for text in label["openfda"].get("generic_name", []))
        ]
        if labels:
            rows.append(row("MEDICINE", generic, labels[0]))
        else:
            print("no US label:", generic)
    with (OUT.parent / "medicine_reference" / "medicine_information.csv").open(
        "w", encoding="utf-8", newline=""
    ) as file:
        writer = csv.DictWriter(file, rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print("medicine_information", len(rows))


if __name__ == "__main__":
    main()
