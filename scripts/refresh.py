#!/usr/bin/env python3
"""Refresh the public Canadian Municipal Elections Database snapshot."""
import argparse
import csv
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
URL = "https://borealisdata.ca/api/access/datafile/463496"
SOURCE = "https://doi.org/10.5683/SP2/4MZJPQ"
PROVINCES = {"British Columbia": "BC", "Alberta": "AB", "Saskatchewan": "SK", "Manitoba": "MB", "Ontario": "ON", "Quebec": "QC", "New Brunswick": "NB", "Nova Scotia": "NS", "Prince Edward Island": "PE", "Newfoundland and Labrador": "NL", "Yukon": "YT", "Northwest Territories": "NT", "Nunavut": "NU"}


def integer(value):
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return None


def refresh(path=None):
    if path:
        raw = Path(path).read_bytes()
    else:
        request = urllib.request.Request(URL, headers={"User-Agent": "CoolCode.ca municipal election data"})
        with urllib.request.urlopen(request, timeout=120) as response:
            raw = response.read()
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), delimiter="\t")
    required = {"race_id", "municipality", "province", "election_year", "position", "first_name", "last_name", "votes_received", "elected", "source"}
    if not required.issubset(reader.fieldnames or []):
        raise ValueError("The election file is missing required columns")
    races = {}
    candidate_count = 0
    for row in reader:
        province = PROVINCES.get(row["province"])
        year = integer(row["election_year"])
        if not province or not year or not row["race_id"]:
            continue
        key = (province, row["race_id"])
        race = races.setdefault(key, {"province": province, "municipality": row["municipality"], "year": year, "position": row["position"], "ward": row["ward"], "source": row["source"], "candidates": []})
        race["candidates"].append({"name": (row["first_name"] + " " + row["last_name"]).strip(), "votes": integer(row["votes_received"]), "elected": integer(row["elected"]) == 1, "acclaimed": integer(row["acclaimed"]) == 1})
        candidate_count += 1
    if candidate_count < 100000 or len(races) < 5000:
        raise ValueError("The election download is unexpectedly small; previous data was kept")
    groups = defaultdict(list)
    for race in races.values():
        candidates = sorted(race["candidates"], key=lambda c: (not c["elected"], -(c["votes"] or 0), c["name"]))
        winners = [c["name"] for c in candidates if c["elected"]]
        ward = race["ward"] if race["ward"] not in ("", "99", "99.0") else ""
        position = race["position"] or "Municipal office"
        title = f'{race["municipality"]} {position}, {race["year"]}' + (f' · Ward {ward}' if ward else "")
        names = "; ".join(c["name"] + (f' — {c["votes"]:,} votes' if c["votes"] is not None else "") + (" (elected)" if c["elected"] else "") + (" (acclaimed)" if c["acclaimed"] else "") for c in candidates)
        details = [["Candidates", names], ["Recorded source", race["source"] or "Not supplied"]]
        if winners:
            details.insert(0, ["Elected", ", ".join(winners)])
        groups[(race["province"], race["municipality"])].append({"t": title, "s": f'{race["province"]} · {len(candidates)} candidate records', "a": race["municipality"], "d": details, "k": names, "l": SOURCE})
    write_groups(groups, candidate_count)


def write_groups(groups, candidate_count):
    destination = ROOT / "web/data"
    destination.mkdir(parents=True, exist_ok=True)
    entries = []
    for (province, place), records in sorted(groups.items()):
        records.sort(key=lambda r: r["t"])
        code = f"{province}:{place}"
        filename = hashlib.sha256(code.encode()).hexdigest()[:16] + ".json"
        atomic_json(destination / filename, records)
        entries.append({"code": code, "name": f"{place}, {province}", "file": filename, "count": len(records)})
    atomic_json(destination / "index.json", {"groups": entries, "count": sum(len(x) for x in groups.values()), "record_count": candidate_count, "retrieved": datetime.now(timezone.utc).date().isoformat(), "edition": "Borealis version 6; election years 1867–2022", "source": SOURCE})
    print(f"Saved {candidate_count:,} candidate records across {len(groups)} communities")


def atomic_json(path, value):
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        json.dump(value, handle, ensure_ascii=False, separators=(",", ":"))
        temporary = Path(handle.name)
    temporary.replace(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", help="Use a previously downloaded official tab-separated file")
    refresh(parser.parse_args().file)
