import argparse
import csv
import json
import re
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


DOI_TAG_RE = re.compile(r"(?i)\bdoi\s*:\s*(10\.\d{4,9}[_/][^\s\"'<>]+)")
DOI_GENERIC_RE = re.compile(r"(?i)(10\.\d{4,9}[_/][^\s\"'<>]+)")


def clean_doi(raw: str) -> str:
    value = raw.strip().strip(".,;)]}>")
    value = value.replace("https://doi.org/", "").replace("http://doi.org/", "")
    m = re.match(r"^(10\.\d{4,9})_(.+)$", value)
    if m:
        value = f"{m.group(1)}/{m.group(2)}"
    return value


def extract_doi(text: str) -> Optional[str]:
    tag_hit = DOI_TAG_RE.search(text)
    if tag_hit:
        return clean_doi(tag_hit.group(1))
    generic_hit = DOI_GENERIC_RE.search(text)
    if generic_hit:
        return clean_doi(generic_hit.group(1))
    return None


def parse_jsonl(input_path: Path, limit: Optional[int]) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    with input_path.open("r", encoding="utf-8") as f:
        for i, line in enumerate(f, start=1):
            if limit is not None and len(rows) >= limit:
                break
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue

            text = obj.get("data", "")
            doi = extract_doi(text)
            if not doi:
                continue

            title_match = re.search(r"Title:(.*?)\nAbstract:", text, flags=re.S)
            title = title_match.group(1).strip() if title_match else ""
            rows.append(
                {
                    "id": str(obj.get("id", "")),
                    "title": title,
                    "doi": doi,
                }
            )
    return rows


def resolve_via_doi_org(doi: str, timeout: int) -> Tuple[str, str, str]:
    doi_url = f"https://doi.org/{quote(doi)}"
    req = Request(
        doi_url,
        headers={
            "User-Agent": "Mozilla/5.0 (DOI resolver script)",
            "Accept": "text/html,application/xhtml+xml",
        },
        method="GET",
    )
    with urlopen(req, timeout=timeout) as resp:
        return doi_url, resp.geturl(), str(resp.status)


def fetch_crossref_url(doi: str, timeout: int) -> str:
    api_url = f"https://api.crossref.org/works/{quote(doi)}"
    req = Request(api_url, headers={"User-Agent": "Mozilla/5.0 (DOI resolver script)"})
    with urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8", errors="replace"))
    message = payload.get("message", {})
    return str(message.get("URL", ""))


def fetch_openalex_links(doi: str, timeout: int) -> Tuple[str, str]:
    api_url = f"https://api.openalex.org/works/https://doi.org/{quote(doi)}"
    req = Request(api_url, headers={"User-Agent": "Mozilla/5.0 (DOI resolver script)"})
    with urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8", errors="replace"))

    primary = payload.get("primary_location") or {}
    landing = str(primary.get("landing_page_url") or "")
    pdf = str(primary.get("pdf_url") or "")
    return landing, pdf


def fetch_unpaywall_links(doi: str, email: str, timeout: int) -> Tuple[str, str, str]:
    api_url = f"https://api.unpaywall.org/v2/{quote(doi)}?email={quote(email)}"
    req = Request(api_url, headers={"User-Agent": "Mozilla/5.0 (DOI resolver script)"})
    with urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8", errors="replace"))

    best = payload.get("best_oa_location") or {}
    landing = str(best.get("url") or "")
    pdf = str(best.get("url_for_pdf") or "")
    is_oa = str(payload.get("is_oa", ""))
    return landing, pdf, is_oa


def run_lookup(rows: List[Dict[str, str]], timeout: int, delay: float, unpaywall_email: str) -> List[Dict[str, str]]:
    by_doi: Dict[str, Dict[str, str]] = {}
    for row in rows:
        doi = row["doi"]
        if doi not in by_doi:
            by_doi[doi] = {"id": row["id"], "title": row["title"], "doi": doi, "count": "1"}
        else:
            by_doi[doi]["count"] = str(int(by_doi[doi]["count"]) + 1)

    out: List[Dict[str, str]] = []
    for doi, info in by_doi.items():
        item = {
            "id": info["id"],
            "title": info["title"],
            "doi": doi,
            "count_in_jsonl": info["count"],
            "doi_url": "",
            "resolved_url": "",
            "crossref_url": "",
            "openalex_landing_url": "",
            "openalex_pdf_url": "",
            "unpaywall_landing_url": "",
            "unpaywall_pdf_url": "",
            "is_oa": "",
            "status": "",
            "error": "",
        }
        try:
            doi_url, resolved_url, status = resolve_via_doi_org(doi, timeout=timeout)
            item["doi_url"] = doi_url
            item["resolved_url"] = resolved_url
            item["status"] = status
        except (HTTPError, URLError, TimeoutError) as e:
            item["error"] = f"doi.org: {e}"

        try:
            item["crossref_url"] = fetch_crossref_url(doi, timeout=timeout)
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as e:
            if item["error"]:
                item["error"] += f" | crossref: {e}"
            else:
                item["error"] = f"crossref: {e}"

        try:
            landing, pdf = fetch_openalex_links(doi, timeout=timeout)
            item["openalex_landing_url"] = landing
            item["openalex_pdf_url"] = pdf
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as e:
            if item["error"]:
                item["error"] += f" | openalex: {e}"
            else:
                item["error"] = f"openalex: {e}"

        if unpaywall_email:
            try:
                up_landing, up_pdf, is_oa = fetch_unpaywall_links(doi, unpaywall_email, timeout=timeout)
                item["unpaywall_landing_url"] = up_landing
                item["unpaywall_pdf_url"] = up_pdf
                item["is_oa"] = is_oa
            except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as e:
                if item["error"]:
                    item["error"] += f" | unpaywall: {e}"
                else:
                    item["error"] = f"unpaywall: {e}"

        out.append(item)
        if delay > 0:
            time.sleep(delay)
    return out


def write_outputs(out_dir: Path, rows: List[Dict[str, str]], lookup_rows: List[Dict[str, str]]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    txt_path = out_dir / "doi_list.txt"
    csv_path = out_dir / "doi_lookup.csv"

    unique_dois = sorted({r["doi"] for r in rows})
    txt_path.write_text("\n".join(unique_dois) + "\n", encoding="utf-8")

    fieldnames = [
        "id",
        "title",
        "doi",
        "count_in_jsonl",
        "doi_url",
        "resolved_url",
        "crossref_url",
        "openalex_landing_url",
        "openalex_pdf_url",
        "unpaywall_landing_url",
        "unpaywall_pdf_url",
        "is_oa",
        "status",
        "error",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(lookup_rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract DOI list from outcome0702.jsonl and resolve original article URLs.")
    parser.add_argument("--input", default="gold_corpus/outcome0702.jsonl", help="Input JSONL path")
    parser.add_argument("--out-dir", default="outputs/doi_lookup", help="Output directory")
    parser.add_argument("--limit", type=int, default=None, help="Only process first N valid DOI rows")
    parser.add_argument("--timeout", type=int, default=20, help="Network timeout seconds")
    parser.add_argument("--delay", type=float, default=0.2, help="Sleep between DOI lookups")
    parser.add_argument("--extract-only", action="store_true", help="Only extract DOI list, no online lookup")
    parser.add_argument("--unpaywall-email", default="", help="Email for Unpaywall API (optional, improves OA/PDF links)")
    args = parser.parse_args()

    input_path = Path(args.input)
    out_dir = Path(args.out_dir)

    rows = parse_jsonl(input_path=input_path, limit=args.limit)
    if not rows:
        print("No DOI extracted.")
        return

    if args.extract_only:
        write_outputs(out_dir=out_dir, rows=rows, lookup_rows=[])
        print(f"Extracted {len(set(r['doi'] for r in rows))} DOIs -> {out_dir / 'doi_list.txt'}")
        return

    lookup_rows = run_lookup(
        rows=rows,
        timeout=args.timeout,
        delay=args.delay,
        unpaywall_email=args.unpaywall_email.strip(),
    )
    write_outputs(out_dir=out_dir, rows=rows, lookup_rows=lookup_rows)
    ok = sum(1 for r in lookup_rows if r["resolved_url"] or r["openalex_landing_url"])
    print(f"Processed {len(lookup_rows)} unique DOIs, resolved {ok} via doi.org/OpenAlex")
    print(f"DOI list: {out_dir / 'doi_list.txt'}")
    print(f"Lookup table: {out_dir / 'doi_lookup.csv'}")


if __name__ == "__main__":
    main()
