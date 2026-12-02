"""Wrap the three hash-bound M5 transfer packets in a local review interface."""

import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys
from zipfile import ZIP_DEFLATED, ZipFile

from bs4 import BeautifulSoup
import pypdfium2


UI = Path(__file__).resolve().parent
ROOT = UI.parents[1]
sys.path.insert(0, str(ROOT))
from backend.reconstruction.models import digest

PRIVATE = ROOT / "data/private_review"
TRANSFER = PRIVATE / "Final_Targeted_Research_20261202/M5_Reviewer_Transfer"
DESTINATION = TRANSFER.parent / "RQ4_Human_Review"
BINDING = PRIVATE / "Formal_Research_Closure_20261202/m5_review_binding.json"
ROLES = {
    "CHECKER": ("Claim_Checker", "JY_Claim_Checker.zip"),
    "R1": ("Usefulness_R1", "WC_Usefulness_R1.zip"),
    "R2": ("Usefulness_R2", "Isaac_Usefulness_R2.zip"),
}
CASE_IDS = [f"M{index:02d}" for index in range(1, 21)]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_csv(source, filename):
    rows = csv.DictReader(io.StringIO(source.read(filename).decode("utf-8-sig"), newline=""))
    return list(rows.fieldnames), list(rows)


def read_static_doc(source, filename):
    return BeautifulSoup(source.read(filename).decode("utf-8-sig"), "html.parser")


def context(source, case):
    raw = read_static_doc(source, f"Context_{case}.html").pre.get_text()
    data = json.loads(raw)
    assert set(data) == {
        "scope", "busy_intervals", "availability_intervals", "buffer_minutes",
        "term_bounds", "explicit_soft_preferences", "note",
    }
    return data


def render_folios(data, cases):
    previews = {}
    with pypdfium2.PdfDocument(data) as document:
        page_numbers = {number for case in cases for number in case["folios"]}
        assert page_numbers == set(range(1, len(document) + 1))
        for number in sorted(page_numbers):
            page = document[number - 1]
            bitmap = page.render(scale=2)
            with io.BytesIO() as output:
                bitmap.to_pil().save(output, "PNG")
                previews[f"Folio_{number}.png"] = output.getvalue()
            bitmap.close()
            page.close()
    return previews


def pack_data(role, source, binding):
    checker = role == "CHECKER"
    expected = binding["manifest"]
    assignment = expected["checker_digest"] if checker else expected["raters"][role]["assignment_digest"]
    eligibility_columns, role_rows = read_csv(source, "Role_Eligibility.csv")
    assert role_rows == [dict.fromkeys(eligibility_columns, "") | {
        "role": role, "assignment_digest": assignment,
    }]
    instructions = read_static_doc(source, "Start.html").select_one("body > p").get_text(" ", strip=True)
    eligibility = re.sub(
        r" (?:If eligible, confirm the statement in Role_Eligibility\.csv with your actual identity and review date\.|"
        r"Work independently and confirm eligibility with your name and date\.)$",
        "", instructions,
    )
    assert eligibility != instructions

    return_file = "Claim_Checks.csv" if checker else "Ratings.csv"
    columns, rows = read_csv(source, return_file)
    cases = [{"id": case, "context": context(source, case), "items": []} for case in CASE_IDS]
    lookup = {case["id"]: case for case in cases}
    assets = {}
    if checker:
        assert len(rows) == binding["claim_units"] == 517
        assert len({row["review_unit_id"] for row in rows}) == 517
        assets["Source_Folios.pdf"] = source.read("Source_Folios.pdf")
        assert sha(assets["Source_Folios.pdf"]) == binding["source_folios_sha256"]
        assert [row["case"] for row in binding["case_sources"]] == CASE_IDS
        for entry in binding["case_sources"]:
            lookup[entry["case"]].update(
                folios=entry["review_pdf_pages"], originalPages=entry["original_pdf_pages"],
            )
        assets.update(render_folios(assets["Source_Folios.pdf"], cases))
        for row in rows:
            assert not row["actual_label"] and not row["adjudication"]
            row["display_value"] = json.loads(row["value"])
    else:
        assert [[r["case_id"], r["output_label"]] for r in rows] == expected["raters"][role]["expected_rows"]
        assert len(rows) == 40
        for row in rows:
            assert not any(row[field] for field in columns[3:])
            file = row["file"]
            assert file == f'Case_{row["case_id"]}_{row["output_label"]}.html'
            assert re.fullmatch(r"Case_M\d\d_[A-Z]\.html", file)
            assets[file] = source.read(file)
            page = read_static_doc(source, file)
            assert len(page.select("pre")) == 1
            row["output_text"] = page.pre.get_text()
        derived_assignment = [[row["case_id"], row["output_label"], sha(assets[row["file"]])] for row in rows]
        assert digest(derived_assignment) == assignment
    for index, row in enumerate(rows):
        lookup[row["case_id"]]["items"].append(index)
    assert all(case["items"] and (checker or len(case["items"]) == 2) for case in cases)
    return {
        "role": role, "assignment": assignment, "eligibility": eligibility,
        "eligibilityColumns": eligibility_columns, "returnFile": return_file,
        "returnColumns": columns, "items": rows, "cases": cases,
    }, assets


def package():
    binding = json.loads(BINDING.read_text(encoding="utf-8-sig"))
    template = (UI / "Start.html").read_text(encoding="utf-8")
    standalone = {name: (UI / name).read_bytes() for name in ("review.css", "review.js")}
    standalone["Open first.txt"] = (
        "Extract this package into a private folder, then open Start.html in a browser.\r\n"
        "Complete the review independently. The page saves your progress locally in that browser.\r\n"
        "At the end, use Download review ZIP and return the downloaded file to the study coordinator.\r\n"
    ).encode("ascii")
    assert DESTINATION.resolve().is_relative_to(ROOT)
    DESTINATION.mkdir(parents=True, exist_ok=True)
    for role, (original, filename) in ROLES.items():
        source_path = TRANSFER / (original + ".zip")
        assert sha(source_path.read_bytes()) == binding["zip_sha256"][role]
        with ZipFile(source_path) as source:
            assert source.testzip() is None
            data, assets = pack_data(role, source, binding)
        encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
        files = {"Start.html": template.replace("__M5_DATA__", encoded).encode("utf-8"), **standalone, **assets}
        target = DESTINATION / filename
        staged = target.with_suffix(".pending")
        with ZipFile(staged, "x", compression=ZIP_DEFLATED) as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        with ZipFile(staged) as archive:
            assert archive.testzip() is None and set(archive.namelist()) == set(files)
            assert all(archive.read(name) == content for name, content in files.items())
        staged.replace(target)
        print(f"{target.name} · {len(data['cases'])} cases · {len(data['items'])} items · {sha(target.read_bytes())}")


if __name__ == "__main__":
    package()
