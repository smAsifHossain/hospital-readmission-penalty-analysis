"""
download_data.py
----------------
Download every raw CMS file this project uses into data/raw/.

Why a script instead of "go to the website and click download":
  * Anyone can rebuild the project from scratch with one command.
  * Every file is pulled from an official CMS URL, so the source is auditable.
  * A manifest (data/raw/MANIFEST.csv) records the URL, the download date, the size
    and a SHA-256 hash of each file, so you can prove the data has not been edited.

The files are saved exactly as CMS publishes them (only the file name changes, so the
names are short and consistent). One exception: the HCAHPS patient-survey file is
173 MB, too big for GitHub, so we keep the full file out of git and also save a small
extract with only the one row per hospital we use (the summary star rating).

Usage (from the repo root):
    python scripts/download_data.py
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import urllib.request
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = REPO_ROOT / "data" / "raw"

# Each entry: local file name -> where it comes from.
# "zip_member" means the URL is a .zip and we keep only that one file from inside it.
SOURCES = [
    {
        "name": "hrrp_fy2027_supplemental.txt",
        "url": "https://www.cms.gov/files/zip/fy-2027-hospital-readmissions-reduction-program-supplemental-data-file.zip",
        "zip_member": "FY2027_HRRP_Supplemental_File - FR FY 2027 Tab.txt",
        "what": "FY 2027 HRRP supplemental file: payment adjustment factor, ERR, peer-group median ERR "
                "and DRG payment ratio per hospital and condition (IPPS final rule, Aug 2026, with Oct 2026 update)",
    },
    {
        "name": "hrrp_fy2026_supplemental.txt",
        "url": "https://www.cms.gov/files/zip/fy2026-hospital-readmissions-reduction-program-supplemental-data-file.zip",
        "zip_member": "FR FY 2026.txt",
        "what": "FY 2026 HRRP supplemental file (same layout, previous year) for the year-over-year trend",
    },
    {
        "name": "hrrp_fy2026_hospital_rates.csv",
        "url": "https://data.cms.gov/provider-data/sites/default/files/resources/"
               "a171bc36c488d3e0dc33ec63abb469a6_1770163617/FY_2026_Hospital_Readmissions_Reduction_Program_Hospital.csv",
        "zip_member": None,
        "what": "Provider Data Catalog HRRP hospital file (FY 2026 program year): predicted and expected "
                "readmission rates and readmission counts per hospital and condition",
    },
    {
        "name": "hospital_general_info.csv",
        "url": "https://data.cms.gov/provider-data/sites/default/files/resources/"
               "d3bf87c5505155f549d603688414f3c6_1793059553/Hospital_General_Information_2.csv",
        "zip_member": None,
        "what": "Hospital General Information: name, address, county, type, ownership, overall star rating",
    },
    {
        "name": "medicare_inpatient_by_provider_2024.csv",
        "url": "https://data.cms.gov/sites/default/files/2026-04/"
               "d9525c59-002b-45b3-af22-c81061a62dcd/mup_inp_ry26_p04_v10_dy24_prv.csv",
        "zip_member": None,
        "what": "Medicare Inpatient Hospitals by Provider, calendar year 2024: FFS discharges and Medicare payments",
    },
    {
        "name": "ipps_fy2027_impact_file.txt",
        "url": "https://www.cms.gov/files/zip/fy2027-ipps-fr-impact-file.zip",
        "zip_member": "FY 2027 IPPS Impact File - Correction Notice.txt",
        "what": "FY 2027 IPPS impact file (correction notice version, Sep 2026): beds, teaching intensity, "
                "DSH, urban/rural, ownership, IME and outlier factors",
    },
    {
        "name": "hcahps_hospital.csv",
        "url": "https://data.cms.gov/provider-data/sites/default/files/resources/"
               "78a50346fbe828ea0ce2837847af6a7c_1792599592/HCAHPS-Hospital.csv",
        "zip_member": None,
        "what": "HCAHPS patient survey, hospital level (full file, 173 MB, not committed to git)",
    },
]


def download(url: str) -> bytes:
    """Fetch a URL and return its bytes (Python's default User-Agent works on both CMS sites)."""
    with urllib.request.urlopen(url, timeout=300) as response:
        return response.read()


def save_source(source: dict) -> bytes:
    """Download one source and write it into data/raw/. Returns the bytes written."""
    payload = download(source["url"])
    if source["zip_member"]:
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            payload = archive.read(source["zip_member"])
    (RAW_DIR / source["name"]).write_bytes(payload)
    return payload


def write_hcahps_extract() -> bytes:
    """
    Keep only the summary star rating rows (one per hospital) from the big HCAHPS file.
    The columns are copied unchanged; only rows are filtered.
    """
    source = RAW_DIR / "hcahps_hospital.csv"
    target = RAW_DIR / "hcahps_star_rating.csv"
    with source.open(newline="", encoding="utf-8") as fin, target.open("w", newline="", encoding="utf-8") as fout:
        reader = csv.reader(fin)
        writer = csv.writer(fout, quoting=csv.QUOTE_MINIMAL)
        header = next(reader)
        writer.writerow(header)
        measure_col = header.index("HCAHPS Measure ID")
        for row in reader:
            if row[measure_col] == "H_STAR_RATING":
                writer.writerow(row)
    return target.read_bytes()


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    today = dt.date.today().isoformat()
    manifest_rows = []

    for source in SOURCES:
        print(f"Downloading {source['name']} ...")
        payload = save_source(source)
        manifest_rows.append([source["name"], source["url"], source["zip_member"] or "", today,
                              len(payload), hashlib.sha256(payload).hexdigest(), source["what"]])

    print("Writing hcahps_star_rating.csv (summary star rating rows only) ...")
    payload = write_hcahps_extract()
    manifest_rows.append(["hcahps_star_rating.csv", "derived from hcahps_hospital.csv", "", today,
                          len(payload), hashlib.sha256(payload).hexdigest(),
                          "Rows of the HCAHPS file where HCAHPS Measure ID = H_STAR_RATING (columns unchanged)"])

    with (RAW_DIR / "MANIFEST.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["file", "source_url", "file_inside_zip", "downloaded_on", "bytes", "sha256", "description"])
        writer.writerows(manifest_rows)

    print(f"Done. {len(manifest_rows)} files in {RAW_DIR.relative_to(REPO_ROOT)}; see MANIFEST.csv")


if __name__ == "__main__":
    main()
