"""Builds the rare-disease medicine files in datasets/rare_medicines from official sources.

    python datasets/build_rare_medicines.py

Nothing is written by hand except the list of medicines below and the findings from the lists of
the Indian regulator (datasets/rare_medicines/india_findings.csv). Approval, orphan designation,
marketing and supply stay in separate columns, because one does not follow from another.
"""

import csv
import datetime
import html
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "datasets" / "rare_medicines"
INDIA = REPO / "datasets" / "rare_medicines" / "india_findings.csv"
CACHE = Path.home() / ".mediguard" / "datasets" / "raw" / "rare-medicines"
AGENT = {"User-Agent": "medicine-reference-research/1.0 (generic research client)"}
TODAY = datetime.date.today().isoformat()

EMA = "https://www.ema.europa.eu/en/documents/report/medicines-output-{}-report_en.json"
FDA = "https://api.fda.gov/drug/{}.json"
OOPD = "https://www.accessdata.fda.gov/scripts/opdlisting/oopd/"
ORPHA = "https://api.orphadata.com/rd-cross-referencing/orphacodes/names/{}"
DAILYMED = "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={}"

# generic name, name in the EU, name in the US, Orphanet names of the rare diseases
MEDICINES = [
    ("Nusinersen", "Spinraza", "Spinraza", "Proximal spinal muscular atrophy"),
    ("Risdiplam", "Evrysdi", "Evrysdi", "Proximal spinal muscular atrophy"),
    ("Onasemnogene abeparvovec", "Zolgensma", "Zolgensma", "Proximal spinal muscular atrophy"),
    ("Imiglucerase", "Cerezyme", "Cerezyme", "Gaucher disease"),
    ("Velaglucerase alfa", "Vpriv", "Vpriv", "Gaucher disease"),
    ("Eliglustat", "Cerdelga", "Cerdelga", "Gaucher disease"),
    ("Miglustat", "Zavesca", "Zavesca", "Gaucher disease"),
    ("Agalsidase beta", "Fabrazyme", "Fabrazyme", "Fabry disease"),
    ("Agalsidase alfa", "Replagal", "Replagal", "Fabry disease"),
    ("Migalastat", "Galafold", "Galafold", "Fabry disease"),
    ("Alglucosidase alfa", "Myozyme", "Lumizyme", "Glycogen storage disease due to acid maltase deficiency"),
    ("Avalglucosidase alfa", "Nexviadyme", "Nexviazyme", "Glycogen storage disease due to acid maltase deficiency"),
    ("Laronidase", "Aldurazyme", "Aldurazyme", "Mucopolysaccharidosis type 1"),
    ("Idursulfase", "Elaprase", "Elaprase", "Mucopolysaccharidosis type 2"),
    ("Elosulfase alfa", "Vimizim", "Vimizim", "Mucopolysaccharidosis type 4A"),
    ("Galsulfase", "Naglazyme", "Naglazyme", "Mucopolysaccharidosis type 6"),
    ("Vestronidase alfa", "Mepsevii", "Mepsevii", "Mucopolysaccharidosis type 7"),
    ("Cerliponase alfa", "Brineura", "Brineura", "CLN2 disease"),
    ("Sebelipase alfa", "Kanuma", "Kanuma", "Lysosomal acid lipase deficiency"),
    ("Olipudase alfa", "Xenpozyme", "Xenpozyme", "Niemann-Pick disease type B"),
    ("Asfotase alfa", "Strensiq", "Strensiq", "Hypophosphatasia"),
    ("Burosumab", "Crysvita", "Crysvita", "X-linked hypophosphatemia"),
    ("Eculizumab", "Soliris", "Soliris", "Paroxysmal nocturnal hemoglobinuria"),
    ("Ravulizumab", "Ultomiris", "Ultomiris", "Paroxysmal nocturnal hemoglobinuria"),
    ("Iptacopan", "Fabhalta", "Fabhalta", "Paroxysmal nocturnal hemoglobinuria"),
    ("Pegcetacoplan", "Aspaveli", "Empaveli", "Paroxysmal nocturnal hemoglobinuria"),
    ("Emicizumab", "Hemlibra", "Hemlibra", "Hemophilia A"),
    ("Lanadelumab", "Takhzyro", "Takhzyro", "Hereditary angioedema"),
    ("Icatibant", "Firazyr", "Firazyr", "Hereditary angioedema"),
    ("Tafamidis", "Vyndaqel", "Vyndamax", "ATTRV30M amyloidosis"),
    ("Patisiran", "Onpattro", "Onpattro", "Hereditary ATTR amyloidosis"),
    ("Vutrisiran", "Amvuttra", "Amvuttra", "Hereditary ATTR amyloidosis"),
    ("Givosiran", "Givlaari", "Givlaari", "Acute intermittent porphyria"),
    ("Lumasiran", "Oxlumo", "Oxlumo", "Primary hyperoxaluria type 1"),
    ("Sapropterin", "Kuvan", "Kuvan", "Phenylketonuria"),
    ("Pegvaliase", "Palynziq", "Palynziq", "Phenylketonuria"),
    ("Nitisinone", "Orfadin", "Orfadin", "Tyrosinemia type 1"),
    ("Carglumic acid", "Carbaglu", "Carbaglu", "Hyperammonemia due to N-acetylglutamate synthase deficiency"),
    ("Glycerol phenylbutyrate", "Ravicti", "Ravicti", "Urea cycle disorder"),
    ("Ivacaftor", "Kalydeco", "Kalydeco", "Cystic fibrosis"),
    ("Lumacaftor and ivacaftor", "Orkambi", "Orkambi", "Cystic fibrosis"),
    ("Cannabidiol", "Epidyolex", "Epidiolex", "Dravet syndrome;Lennox-Gastaut syndrome"),
    ("Fenfluramine", "Fintepla", "Fintepla", "Dravet syndrome;Lennox-Gastaut syndrome"),
    ("Efgartigimod alfa", "Vyvgart", "Vyvgart", "Myasthenia gravis"),
    ("Satralizumab", "Enspryng", "Enspryng", "Neuromyelitis optica spectrum disorder"),
    ("Luspatercept", "Reblozyl", "Reblozyl", "Beta-thalassemia"),
    ("Bosentan", "Tracleer", "Tracleer", "Pulmonary arterial hypertension"),
    ("Ambrisentan", "Volibris", "Letairis", "Pulmonary arterial hypertension"),
    ("Macitentan", "Opsumit", "Opsumit", "Pulmonary arterial hypertension"),
    ("Riociguat", "Adempas", "Adempas", "Pulmonary arterial hypertension;Chronic thromboembolic pulmonary hypertension"),
    ("Selexipag", "Uptravi", "Uptravi", "Pulmonary arterial hypertension"),
    ("Trientine tetrahydrochloride", "Cuprior", "Cuvrior", "Wilson disease"),
    ("Vosoritide", "Voxzogo", "Voxzogo", "Achondroplasia"),
    ("Setmelanotide", "Imcivree", "Imcivree", "Bardet-Biedl syndrome"),
    ("Eteplirsen", "Exondys", "Exondys 51", "Duchenne muscular dystrophy"),
    ("Vamorolone", "Agamree", "Agamree", "Duchenne muscular dystrophy"),
]  # fmt: skip


def text_of(value: str) -> str:
    # The agency's file marks lost characters, such as a curly apostrophe, with U+FFFD.
    plain = html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(value or "")))
    return re.sub(r"\s+", " ", plain.replace("\ufffd", "'")).strip()


def shorten(text: str, limit: int) -> str:
    """Whole sentences up to the limit. Says so when something was left out."""
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("; "))
    return (cut[: end + 1] if end > limit // 3 else cut.rsplit(" ", 1)[0]) + " […]"


EUROPEAN, AMERICAN, COMPACT = "%d/%m/%Y", "%m/%d/%Y", "%Y%m%d"


def day(value: str | None, pattern: str) -> str:
    """A date of a source, as 2028-02-29. The two agencies write day and month the other way round."""
    try:
        return datetime.datetime.strptime((value or "").strip(), pattern).date().isoformat()
    except ValueError:
        return ""


def strength_of(text: str) -> str:
    """ "EQ 12MG BASE/5ML (EQ 2.4MG BASE/ML)" becomes "12 mg/5 ml"."""
    text = re.sub(r"\s*\([^)]*\)", "", text).replace("EQ ", "").replace(" BASE", "")
    text = re.sub(r"(?<=\d)\s*(MG|MCG|GM|ML|UNITS|G)\b", lambda m: " " + m[1].lower(), text)
    return re.sub(r"/(MG|ML|VIAL|PACKET)", lambda m: "/" + m[1].lower(), text).replace(" gm", " g")


def cached(name: str, load):
    path = CACHE / f"{re.sub(r'[^A-Za-z0-9]+', '-', name)}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    value = load()
    path.write_text(json.dumps(value), encoding="utf-8")
    return value


def fda(kind: str, search: str) -> list[dict]:
    answer = requests.get(
        FDA.format(kind), params={"search": search, "limit": 20}, headers=AGENT, timeout=40
    )
    if answer.status_code == 404:  # it answers 404 when nothing fits
        return []
    answer.raise_for_status()
    return answer.json()["results"]


def orphan_designations(name: str) -> list[dict]:
    """The FDA list of orphan designations: one dictionary per designation."""
    session = requests.Session()
    session.headers.update(AGENT)
    session.get(OOPD, timeout=40)
    page = session.post(
        OOPD + "OOPD_Results.cfm",
        data={
            "Product_name": name,
            "sponsor_name": "",
            "Designation": "",
            "Designation_Start_Date": "01/01/1983",
            "Designation_End_Date": datetime.date.today().strftime("%m/%d/%Y"),
            "Search_param": "DESDATE",
            "Output_Format": "Detailed",
            "Sort_order": "GENERIC_NAME",
            "RecordsPerPage": "50",
            "newSearch": "Run Search",
        },
        headers={"Referer": OOPD},
        timeout=60,
    )
    page.raise_for_status()
    text = text_of(re.sub(r"(?s)<(script|style).*?</\1>", " ", page.text))
    names = (
        "Generic Name|Trade Name|Date Designated|Orphan Designation Status|Orphan Designation|"
        "Marketing Approval Date|Approved Labeled Indication|Exclusivity End Date|"
        r"Exclusivity Protected Indication\s*\*|Sponsor|Date Designation Withdrawn or Revoked"
    )
    found = []
    for block in text.split("Result Number:")[1:]:
        parts = re.split(rf"({names})\s*:", block)
        found.append({parts[i].strip(): parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)})
    return found


def orpha_code(name: str) -> str:
    answer = requests.get(ORPHA.format(name), params={"lang": "en"}, headers=AGENT, timeout=40)
    if answer.status_code != 200:
        return ""
    result = answer.json()["data"]["results"]
    return str((result[0] if isinstance(result, list) else result).get("ORPHAcode", ""))


def main() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    (REPO / "datasets" / "rare_medicines").mkdir(exist_ok=True)

    def ema(kind: str) -> list[dict]:
        answer = requests.get(EMA.format(kind), headers=AGENT, timeout=60)
        answer.raise_for_status()
        return answer.json()["data"]

    europe = {
        text_of(row["name_of_medicine"]).lower(): row
        for row in cached("ema-medicines", lambda: ema("medicines_json"))
        if row["category"] == "Human"
    }
    designations = cached("ema-orphans", lambda: ema("orphan_designations-json"))
    with INDIA.open(encoding="utf-8", newline="") as file:
        india = {row["generic_name"]: row for row in csv.DictReader(file)}

    def look_up(entry):
        generic, _, us_name, diseases = entry
        short = generic.split(" and ")[0]
        return {
            "approvals": cached(
                f"approval {us_name}",
                lambda: fda("drugsfda", f'products.brand_name:"{us_name}"'),
            ),
            "labels": cached(
                f"label {us_name}", lambda: fda("label", f'openfda.brand_name:"{us_name}"')
            ),
            "orphans": cached(f"orphan {short}", lambda: orphan_designations(short)),
            "codes": {
                name: cached(f"orpha {name}", lambda name=name: orpha_code(name))
                for name in diseases.split(";")
            },
        }

    with ThreadPoolExecutor(6) as pool:
        found = dict(zip((m[0] for m in MEDICINES), pool.map(look_up, MEDICINES), strict=True))

    medicines, countries, supplies = [], [], []
    for generic, eu_name, us_name, _ in MEDICINES:
        us, eu = (
            found[generic],
            europe.get(eu_name.lower()) or europe.get(eu_name.split()[0].lower()),
        )
        if eu is None:  # listed with its earlier name in brackets
            eu = next((r for name, r in europe.items() if name.startswith(eu_name.lower())), None)
        status_us, facts = american(generic, us_name, us)
        status_eu = european(generic, eu_name, eu, designations)
        status_in = indian(generic, india.get(generic))
        name = eu_name if eu else us_name
        group = text_of(eu["pharmacotherapeutic_group_human"]) if eu else ""
        diseases = "; ".join(
            f"{disease} (ORPHA:{code})" if code else disease
            for disease, code in us["codes"].items()
        )
        medicines.append(
            {
                "medicine_name": name,
                "generic_name": generic,
                "other_brands": us_name if us_name != name else "",
                "manufacturer": status_eu["authorisation_holder"]
                or status_us["authorisation_holder"],
                "dosage_form": facts["dosage_form"],
                "route": facts["route"],
                "strength": facts["strength"],
                "therapeutic_category": group if group.lower() != generic.lower() else "",
                "atc_code": eu["atc_code_human"] if eu else "",
                "associated_diseases": diseases,
                "source_code": "EMA" if eu else "FDA",
                "source_url": status_eu["official_url"] or status_us["official_url"],
                "last_verified": TODAY,
            }
        )
        countries += [status_in, status_us, status_eu]
        supplies.append(
            {
                "generic_name": generic,
                "country_code": "IN",
                "supply_status": "SUPPLY_NOT_CONFIRMED",
                "distributor": "",
                "distribution_notes": "No live source for stock or distribution in India is connected.",
                "procurement": (
                    "Ask the treating hospital or a Centre of Excellence for rare diseases how this "
                    "medicine can be obtained."
                ),
                "patient_support_url": "https://rarediseases.mohfw.gov.in/",
                "source_code": "NPRD",
                "source_url": "https://rarediseases.mohfw.gov.in/",
                "last_verified": TODAY,
            }
        )
    for name, rows in (
        ("rare_medicines", medicines),
        ("rare_country_status", countries),
        ("rare_availability", supplies),
    ):
        with (OUT / f"{name}.csv").open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, rows[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        print(name, len(rows))


def row(generic: str, code: str, country: str, regulator: str, source: str, **values) -> dict:
    empty = {
        "generic_name": generic,
        "country_code": code,
        "country_name": country,
        "product_name": "",
        "authorisation_holder": "",
        "regulator": regulator,
        "approval_status": "STATUS_UNKNOWN",
        "approval_date": "",
        "authorisation_number": "",
        "orphan_status": "STATUS_UNKNOWN",
        "orphan_date": "",
        "orphan_designation": "",
        "marketing_status": "STATUS_UNKNOWN",
        "approved_indication": "",
        "official_url": "",
        "orphan_url": "",
        "remarks": "",
        "source_code": source,
        "last_verified": TODAY,
    }
    assert set(values) <= set(empty), set(values) - set(empty)  # noqa: S101
    return empty | values


def american(generic: str, name: str, found: dict) -> tuple[dict, dict]:
    word = generic.split()[0].lower()
    values, facts = {}, {"dosage_form": "", "route": "", "strength": ""}
    products, numbers, dates, sponsors = [], [], [], []
    for approval in found["approvals"]:
        mine = [
            p
            for p in approval.get("products", [])
            if p["brand_name"].lower().split()[0] == name.lower().split()[0]
            and any(word in i["name"].lower() for i in p.get("active_ingredients", []))
        ]
        if not mine:
            continue
        products += mine
        numbers.append(approval["application_number"])
        sponsors.append(approval["sponsor_name"])
        dates += [
            day(s.get("submission_status_date"), COMPACT)
            for s in approval.get("submissions", [])
            if s["submission_type"] == "ORIG" and s.get("submission_status") == "AP"
        ]
    label = next(
        (
            label
            for label in found["labels"]
            if any(word in text.lower() for text in label["openfda"].get("generic_name", []))
        ),
        None,
    )
    orphan = [
        o
        for o in found["orphans"]
        if not o.get("Date Designation Withdrawn or Revoked") and o.get("Date Designated")
    ]
    mine = [o for o in orphan if name.lower().split()[0] in o.get("Trade Name", "").lower()]
    approved_orphans = [o for o in mine if day(o.get("Marketing Approval Date"), AMERICAN)]
    if products:
        marketed = {p.get("marketing_status") for p in products} & {
            "Prescription",
            "Over-the-counter",
        }
        values |= {
            "product_name": name,
            "authorisation_holder": sponsors[0].title(),
            "approval_status": "APPROVED_IN_COUNTRY",
            "approval_date": min((d for d in dates if d), default=""),
            "authorisation_number": ", ".join(dict.fromkeys(numbers)),
            "marketing_status": "MARKETED" if marketed else "DISCONTINUED",
            "official_url": (
                "https://www.accessdata.fda.gov/scripts/cder/daf/index.cfm?"
                f"event=overview.process&ApplNo={numbers[0][-6:]}"
            ),
            "remarks": "Marketing status as listed in Drugs@FDA. It does not show stock.",
        }
        facts = {
            "dosage_form": joined(p.get("dosage_form") for p in products),
            "route": joined(p.get("route") for p in products),
            "strength": "; ".join(
                dict.fromkeys(
                    " + ".join(strength_of(i.get("strength", "")) for i in p["active_ingredients"])
                    for p in sorted(products, key=lambda p: p["product_number"])
                )
            )[:200],
        }
    elif approved_orphans:
        first = min(approved_orphans, key=lambda o: day(o["Marketing Approval Date"], AMERICAN))
        values |= {
            "product_name": name,
            "authorisation_holder": first["Sponsor"].split(",")[0],
            "approval_status": "APPROVED_IN_COUNTRY",
            "approval_date": day(first["Marketing Approval Date"], AMERICAN),
            "official_url": OOPD,
            "remarks": "Approval date from the FDA list of orphan designations and approvals.",
        }
    else:
        values |= {
            "approval_status": "NOT_APPROVED_IN_SOURCE",
            "official_url": "https://www.accessdata.fda.gov/scripts/cder/daf/index.cfm",
            "remarks": f"{name} was not found in Drugs@FDA on the day of the check.",
        }
    if label:
        text = text_of(" ".join(label.get("indications_and_usage", [])))
        text = re.sub(r"^1\s*INDICATIONS (AND|&) USAGE\s*", "", text, flags=re.I)
        values["approved_indication"] = shorten(text, 900)
        values["official_url"] = DAILYMED.format(label["set_id"])
        if not facts["dosage_form"]:
            facts["route"] = joined(label["openfda"].get("route", []))
    if mine:  # only those of this product: others may belong to another company
        first = min(mine, key=lambda o: day(o["Date Designated"], AMERICAN))
        values |= {
            "orphan_status": "ORPHAN_DESIGNATED",
            "orphan_date": day(first["Date Designated"], AMERICAN),
            "orphan_designation": shorten(first["Orphan Designation"], 300),
            "orphan_url": OOPD,
        }
    return row(
        generic, "US", "United States", "US Food and Drug Administration", "FDA", **values
    ), facts


def joined(values) -> str:
    words = dict.fromkeys(v.strip().capitalize() for v in values if v)
    return ", ".join(words)[:120]


def european(generic: str, name: str, found: dict | None, designations: list[dict]) -> dict:
    values = {}
    if found:
        approved = found["medicine_status"] == "Authorised"
        values = {
            "product_name": text_of(found["name_of_medicine"]),
            "authorisation_holder": text_of(
                found["marketing_authorisation_developer_applicant_holder"]
            ),
            "approval_status": "APPROVED_IN_COUNTRY" if approved else "NOT_APPROVED_IN_SOURCE",
            "approval_date": day(found["marketing_authorisation_date"], EUROPEAN)
            if approved
            else "",
            "authorisation_number": found["ema_product_number"],
            "approved_indication": (
                shorten(text_of(found["therapeutic_indication"]), 900) if approved else ""
            ),
            "official_url": found["medicine_url"],
            "remarks": (
                "The EMA does not list in which member states a medicine is on sale."
                if approved
                else f"Status at the EMA: {found['medicine_status'].lower()}."
            ),
        }
    else:
        values = {
            "official_url": "https://www.ema.europa.eu/en/medicines",
            "remarks": (
                f"{name} is not in the EMA list. A single member state may still have authorised it."
            ),
        }
    # Only those of this product. The same substance can be designated for another company.
    number = found["ema_product_number"] if found else None
    mine = [
        d
        for d in designations
        if d["status"] == "Positive"
        and (
            name.lower() in text_of(d["medicine_name"]).lower().split()
            or (number and number in d["related_ema_product_number"])
        )
    ]
    if mine:
        first = min(
            mine, key=lambda d: day(d["date_of_designation_or_refusal"], EUROPEAN) or "9999"
        )
        values |= {
            "orphan_status": "ORPHAN_DESIGNATED",
            "orphan_date": day(first["date_of_designation_or_refusal"], EUROPEAN),
            "orphan_designation": shorten(text_of(first["intended_use"]), 300),
            "orphan_url": first["orphan_designation_url"],
        }
    return row(generic, "EU", "European Union", "European Medicines Agency", "EMA", **values)


def indian(generic: str, found: dict | None) -> dict:
    page = "https://cdsco.gov.in/opencms/opencms/en/Approval_new/Approved-New-Drugs/"
    if found:
        values = {
            "product_name": found["product"],
            "approval_status": "APPROVED_IN_COUNTRY",
            "approval_date": found["approval_date"],
            "approved_indication": found["indication_in_short"],
            "remarks": f"Listed in “{found['list']}”. The list does not name brands or companies.",
        }
    else:
        values = {
            "remarks": (
                "Not found in the CDSCO lists of new drugs from 2008 to 2026 that were checked. "
                "Biological medicines are approved by another division and are not in those lists."
            )
        }
    return row(
        generic, "IN", "India", "Central Drugs Standard Control Organisation", "CDSCO",
        official_url=page, **values,
    )  # fmt: skip


if __name__ == "__main__":
    main()
