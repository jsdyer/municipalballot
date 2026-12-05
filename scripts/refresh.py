#!/usr/bin/env python3
"""Refresh the public Canadian Municipal Elections Database snapshot."""
import argparse
import csv
from collections import defaultdict
from datetime import date, datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
API = "https://borealisdata.ca/api/datasets/:persistentId/?persistentId=doi:10.5683/SP2/4MZJPQ"
SOURCE = "https://doi.org/10.5683/SP2/4MZJPQ"
PROVINCES = {"British Columbia": "BC", "Alberta": "AB", "Saskatchewan": "SK", "Manitoba": "MB", "Ontario": "ON", "Quebec": "QC", "New Brunswick": "NB", "Nova Scotia": "NS", "Prince Edward Island": "PE", "Newfoundland and Labrador": "NL", "Yukon": "YT", "Northwest Territories": "NT", "Nunavut": "NU"}


def integer(value):
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return None


def download(url):
    request = urllib.request.Request(url, headers={"User-Agent": "CoolCode.ca municipal election data"})
    with urllib.request.urlopen(request, timeout=120) as response:
        data = response.read(128_000_001)
    if len(data) > 128_000_000:
        raise ValueError("Review unexpectedly large archive")
    return data


def release(document):
    dataset = document["data"]
    version = dataset["latestVersion"]
    if (dataset["persistentUrl"] != SOURCE or version["versionState"] != "RELEASED"
            or version["license"]["name"] != "CC0 1.0"):
        raise ValueError("Review dataset, release status or licence")
    files = [f["dataFile"] for f in version["files"] if f["dataFile"]["filename"] == "elec.tab"]
    if len(files) != 1 or files[0]["contentType"] != "text/tab-separated-values":
        raise ValueError("Review changed candidate file")
    return (int(version["versionNumber"]), int(version["versionMinorNumber"])), int(files[0]["id"])


def office_key(office):
    value = office.lower().strip()
    return {"council": "councillor", "councilor": "councillor", "trustee": "school trustee"}.get(value, value)


def national(raw, places):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), delimiter="\t")
    schema = "race_id municipality csd first_name last_name party votes_received total_votes incumbent elected acclaimed gender election_year position ward magnitude source province region"
    if reader.fieldnames != schema.split():
        raise ValueError("Review changed national columns before importing")
    races = {}
    shared = {(p, m) for p, m, _ in places.values()}
    for row in reader:
        province = PROVINCES.get(row["province"])
        year = integer(row["election_year"])
        if not province or not year or not row["race_id"] or not row["municipality"]:
            raise ValueError("Missing race, municipality, province or year")
        csd = row["csd"]
        place = row["municipality"]
        if csd in places:
            p, base, label = places[csd]
            if p != province or place.replace("(", "").replace(")", "") not in (base, label):
                raise ValueError(f"Review changed municipality for {csd}")
            if "(" not in place:
                place = base
        elif (province, place) in shared:
            raise ValueError(f"Review missing or changed census code for {place}")
        # Some 2022 race IDs were reused across nearby municipalities.
        # Use reviewed census IDs here. Many unrelated records have incomplete codes.
        key = (province, row["race_id"], csd if csd in places else "")
        office = row["position"] or "Municipal office"
        race = races.setdefault(key, dict(province=province, place=place, csd=key[-1], year=year,
            office=office, ward=row["ward"], source=row["source"] or "Not supplied", candidates=[]))
        if race["year"] != year:
            raise ValueError("Conflicting year")
        candidate = dict(name=(row["first_name"]+" "+row["last_name"]).strip(),
                         votes=integer(row["votes_received"]), elected=integer(row["elected"]) == 1,
                         acclaimed=integer(row["acclaimed"]) == 1)
        if row["elected"] and integer(row["elected"]) not in (0,1):
            raise ValueError("Review changed elected flag")
        race["candidates"].append(candidate)
    return list(races.values())


def municipal(elections, places):
    races = {}
    for item in elections:
        csd = item["csd"]
        province, place, label = places[csd]
        date.fromisoformat(item["checked"])
        if not item["source"].startswith("https://"):
            raise ValueError("Expected a municipal source link")
        for office in item["races"]:
            key = csd, item["year"], office_key(office["office"])
            candidates = []
            for name, votes, elected, party in office["candidates"]:
                if not name or type(votes) is not int or votes < 0 or type(elected) is not bool:
                    raise ValueError("Invalid municipal candidate")
                candidates.append(dict(name=name, votes=votes, elected=elected, party=party, acclaimed=False))
            if (key in races or not candidates or len({c["name"] for c in candidates}) != len(candidates)
                    or sum(c["elected"] for c in candidates) != office["seats"]):
                raise ValueError("Duplicate or incomplete municipal result")
            races[key] = dict(province=province, place=place, csd=csd, year=item["year"],
                office=office["office"], ward="", source=label+" official results", link=item["source"],
                checked=item["checked"], turnout=item.get("turnout"), special=office.get("by_election", False),
                candidates=candidates)
    return races


def combine(archive, local):
    result = []
    replaced = set()
    for race in archive:
        key = race["csd"], race["year"], office_key(race["office"])
        if key not in local:
            if any(k[:2] == key[:2] for k in local):
                raise ValueError(f"Review additional office in overlapping municipal return {key}")
            result.append(race)
            continue
        # Initials and family-name ordering differ across publishers.
        def totals(r):
            return sorted((c["name"].casefold().split()[-1], str(c["votes"]), c["elected"]) for c in r["candidates"])
        if key in replaced or totals(race) != totals(local[key]):
            raise ValueError(f"Review conflicting local and national results for {key}")
        replaced.add(key)
    return result + list(local.values())


def display(race, places):
    candidates = sorted(race["candidates"], key=lambda c: (not c["elected"], -(c["votes"] or 0), c["name"]))
    winners = [c["name"] for c in candidates if c["elected"]]
    ward = race["ward"] if race["ward"] not in ("", "99", "99.0") else ""
    place = places[race["csd"]][2] if race["csd"] else race["place"]
    title = f'{place} {race["office"]}, {race["year"]}' + (f' · Ward {ward}' if ward else "")
    if race.get("special"):
        title += " · By-election"
    names = "; ".join(c["name"] + (f' — {c["votes"]:,} votes' if c["votes"] is not None else "") + (" (elected)" if c["elected"] else "") + (" (acclaimed)" if c["acclaimed"] else "") for c in candidates)
    details = [["Candidates", names], ["Recorded source", race["source"]]]
    if winners:
        details.insert(0, ["Elected", ", ".join(winners)])
    row = {"t": title, "s": f'{race["province"]} · {len(candidates)} candidate records', "a": place,
           "d": details, "k": names, "l": race.get("link", SOURCE)}
    if race["csd"]:
        row.update(year=race["year"], office=race["office"], candidates=candidates)
        row["k"] += " " + " ".join(c.get("party", "") for c in candidates)
    if race.get("checked"):
        details.append(["Municipal return checked", race["checked"]])
        if race["office"] == "Mayor" and race.get("turnout"):
            details.append(["Whole election", race["turnout"]])
    return row


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def refresh(path=None, metadata=None):
    version, file_id = release(json.loads(Path(metadata).read_bytes() if metadata else download(API)))
    url = f"https://borealisdata.ca/api/access/datafile/{file_id}"
    raw = Path(path).read_bytes() if path else download(url)
    places = json.loads((ROOT/"sources/places.json").read_text())
    local = municipal(json.loads((ROOT/"sources/municipal.json").read_text()), places)
    archive = national(raw, places)
    years = [r["year"] for r in archive]
    count = sum(len(r["candidates"]) for r in archive)
    dest = ROOT/"web/data"
    prior = json.loads((dest/"status.json").read_text()) if (dest/"status.json").exists() else {}
    if (count < prior.get("national_records",123416) or len(archive) < prior.get("national_races",48738)
            or min(years)>1867 or max(years)<prior.get("national_last_year",2022)
            or version < tuple(prior.get("version",[6,0]))):
        raise ValueError("National archive shrank or went backwards. Review before publication.")
    groups = defaultdict(list)
    combined = combine(archive, local)
    for race in combined:
        groups[(race["province"],race["place"])].append(display(race, places))
    now = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
    status = dict(version=list(version), file_id=file_id, sha256=hashlib.sha256(raw).hexdigest(),
        national_records=count, national_races=len(archive), national_last_year=max(years),
        local_last_year=max(k[1] for k in local), count=sum(map(len,groups.values())))
    if not path:
        status["checked_at"] = now
    elif all(prior.get(k)==status[k] for k in ("version","file_id","sha256")) and "checked_at" in prior:
        status["checked_at"] = prior["checked_at"]
    previous = json.loads((dest/"index.json").read_text()) if dest.exists() else {}
    if {g["code"] for g in previous.get("groups",[])} - {f"{p}:{m}" for p,m in groups}:
        raise ValueError("Review removed or renamed municipalities")
    entries = []
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp)/"data"
        stage.mkdir()
        for (province,place), records in sorted(groups.items()):
            records.sort(key=lambda r:r["t"])
            code = f"{province}:{place}"
            filename = hashlib.sha256(code.encode()).hexdigest()[:16]+".json"
            write(stage/filename, records)
            entry = dict(code=code,name=f"{place}, {province}",file=filename,count=len(records))
            if records[0].get("candidates"):
                entry["places"] = sorted({r["a"] for r in records})
            entries.append(entry)
        edition = f'Canadian Municipal Elections Database {version[0]}.{version[1]} · {min(years)}–{max(years)}'
        index = dict(groups=entries,count=status["count"],record_count=sum(len(r["candidates"]) for r in combined),
            retrieved=status.get("checked_at","")[:10],edition=edition,source=SOURCE,
            local_years=sorted({k[1] for k in local}),local_places=sorted({places[k[0]][2] for k in local}))
        write(stage/"status.json",status)
        write(stage/"index.json",index)
        backup = Path(tmp)/"old"
        if dest.exists():
            dest.rename(backup)
        try:
            stage.rename(dest)
        except BaseException:
            if backup.exists():
                backup.rename(dest)
            raise
    print(edition,status)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", help="Replay a downloaded national tab-separated file with --metadata")
    parser.add_argument("--metadata", help="Matching DOI API response for an offline replay")
    args = parser.parse_args()
    if bool(args.file) != bool(args.metadata):
        parser.error("Use --file and --metadata together")
    refresh(args.file,args.metadata)
