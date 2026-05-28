import csv
from pathlib import Path

from datamule import Sheet


BASE_DIR = Path(__file__).resolve().parent
METADATA_DIR = BASE_DIR / "metadata"
INPUT_FILES = [
    METADATA_DIR / "missing_sgml.txt",
    METADATA_DIR / "missing_tar.txt",
]
OUTPUT_CSV = METADATA_DIR / "missing_filings_lookup.csv"
MONTHLY_CSV = METADATA_DIR / "deletions_per_month.csv"
BATCH_SIZE = 25_000

RETURN_COLS = [
    "accessionNumber",
    "cik",
    "submissionType",
    "filingDate",
    "filename",
    "reportDate",
    "detectedTime",
]


def read_accessions(paths: list[Path]) -> list[int]:
    accession_numbers: set[int] = set()

    for path in paths:
        if not path.exists():
            continue

        with path.open("r", encoding="utf-8") as file:
            for line in file:
                accession = line.strip()
                if accession:
                    accession_numbers.add(int(accession))

    return sorted(accession_numbers)


def chunks(items: list[int], size: int):
    for start in range(0, len(items), size):
        yield items[start : start + size]


def as_rows(result):
    if isinstance(result, dict):
        for value in result.values():
            if isinstance(value, list):
                return value
        return [result]

    return result or []


def date_month(value) -> str:
    if not value:
        return ""

    text = str(value)
    if len(text) < 7:
        return ""

    return text[:7]


def write_monthly_csv(rows: list[dict]) -> None:
    accessions_by_month: dict[str, set[str]] = {}

    for row in rows:
        month = date_month(row.get("filingDate"))
        accession = row.get("accessionNumber")

        if not month or not accession:
            continue

        accessions_by_month.setdefault(month, set()).add(str(accession))

    with MONTHLY_CSV.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=["filingMonth", "deletions"])
        writer.writeheader()

        for month in sorted(accessions_by_month):
            writer.writerow(
                {
                    "filingMonth": month,
                    "deletions": len(accessions_by_month[month]),
                }
            )


def main() -> None:
    sheet = Sheet("test")
    accession_numbers = read_accessions(INPUT_FILES)
    rows: list[dict] = []

    with OUTPUT_CSV.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=RETURN_COLS)
        writer.writeheader()

        for batch in chunks(accession_numbers, BATCH_SIZE):
            result = sheet.get_table(
                "sec-filings-lookup",
                accessionNumber=batch,
                returnCols=RETURN_COLS,
                pageSize=BATCH_SIZE,
            )

            for row in as_rows(result):
                output_row = {col: row.get(col, "") for col in RETURN_COLS}
                writer.writerow(output_row)
                rows.append(output_row)

    write_monthly_csv(rows)
    print(f"wrote {OUTPUT_CSV.name}")
    print(f"wrote {MONTHLY_CSV.name}")


if __name__ == "__main__":
    main()
