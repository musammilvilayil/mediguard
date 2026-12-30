"""Writes datasets/rare_medicines/clinical_trials.csv from ClinicalTrials.gov.

    python datasets/build_clinical_trials.py

For every medicine of the rare-disease list: trials that are going on, in which the medicine itself
is studied. All with a site in India, and the newest of the others up to LIMIT. A trial does not
say that a medicine is approved, on sale or in stock.
"""

import csv
import datetime
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from build_rare_medicines import AGENT, MEDICINES

OUT = Path(__file__).resolve().parent / "rare_medicines" / "clinical_trials.csv"
API = "https://clinicaltrials.gov/api/v2/studies"
ONGOING = ("RECRUITING", "NOT_YET_RECRUITING", "ACTIVE_NOT_RECRUITING", "ENROLLING_BY_INVITATION")
LIMIT = 5
PHASES = {"EARLY_PHASE1": "Early phase 1", "NA": ""}
FIELDS = "NCTId|BriefTitle|OverallStatus|Phase|Condition|LocationCountry|LeadSponsorName|LastUpdatePostDate|InterventionName|InterventionOtherName|StudyType"


def studies(name: str) -> list[dict]:
    """Every ongoing trial that names the medicine among its interventions, newest first."""
    found, token = [], None
    while True:
        answer = requests.get(
            API,
            params={
                "query.intr": f'"{name}"',
                "filter.overallStatus": "|".join(ONGOING),
                "fields": FIELDS,
                "sort": "LastUpdatePostDate:desc",
                "pageSize": 100,
                **({"pageToken": token} if token else {}),
            },
            headers=AGENT,
            timeout=40,
        )
        answer.raise_for_status()
        page = answer.json()
        found += page["studies"]
        token = page.get("nextPageToken")
        if not token:
            return found


def row(generic: str, word: str, study: dict) -> dict | None:
    part = study["protocolSection"]
    design = part.get("designModule", {})
    if design.get("studyType") != "INTERVENTIONAL":
        return None
    # The search also finds related substances, so the name has to stand in the list itself.
    given = part.get("armsInterventionsModule", {}).get("interventions", [])
    names = " ".join(" ".join([i.get("name", ""), *i.get("otherNames", [])]) for i in given)
    if word.lower() not in names.lower():
        return None
    places = part.get("contactsLocationsModule", {}).get("locations", [])
    countries = sorted({place["country"] for place in places if place.get("country")})
    phases = [PHASES.get(p, p.replace("PHASE", "Phase ")) for p in design.get("phases", [])]
    number = part["identificationModule"]["nctId"]
    return {
        "generic_name": generic,
        "trial_number": number,
        "title": part["identificationModule"]["briefTitle"][:500],
        "trial_status": part["statusModule"]["overallStatus"],
        "phase": " / ".join(filter(None, phases)),
        "conditions": "; ".join(part.get("conditionsModule", {}).get("conditions", []))[:500],
        "sponsor": part["sponsorCollaboratorsModule"]["leadSponsor"]["name"][:255],
        "countries": "; ".join(countries)[:1000],
        "registry_updated": part["statusModule"]["lastUpdatePostDateStruct"]["date"],
        "source_code": "CTGOV",
        "source_url": f"https://clinicaltrials.gov/study/{number}",
        "last_verified": datetime.date.today().isoformat(),
    }


def in_india(row: dict) -> bool:
    return "India" in row["countries"].split("; ")


def chosen(generic: str) -> list[dict]:
    word = generic.split(" and ")[0].split(" tetra")[0]
    rows = [r for s in studies(word) if (r := row(generic, word, s))]
    india = [r for r in rows if in_india(r)]
    return india + [r for r in rows if not in_india(r)][: max(0, LIMIT - len(india))]


def main() -> None:
    with ThreadPoolExecutor(4) as pool:
        rows = [r for part in pool.map(chosen, [m[0] for m in MEDICINES]) for r in part]
    with OUT.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    with_trials = len({r["generic_name"] for r in rows})
    print(len(rows), "trials for", with_trials, "of", len(MEDICINES), "medicines")
    print(sum(map(in_india, rows)), "with a site in India")


if __name__ == "__main__":
    main()
