# The SEC publishes a lot of filings then deletes them. Here they are.

I recently reprocessed my [SEC Filing Archive](https://datamule.xyz/articles/eleven-missing-sec-filings/) and found some missing filings. Weirdly, I found a filing that was in my SGML Archive, but no longer available on the SEC's Website.

Data to replicate is in metadata/. Deleted Filings are in deleted_archives.


## Missing Filings

We can observe filings by comparing `inventory_sgml_archive.txt`, which is constructed via list operations on my SGML Archive in R2, with `sec_accessions.txt` which is constructed from the SEC's public manifest of filings. [See](https://john-friedman.github.io/datamule-python/datamule-python/utils/convenience/#construct_submissions_data).

As of 5/27/2026, I observe 1,121 filings that are in my archive but not accessible via the SEC.

For example, I have these filings in my archive

```
https://www.sec.gov/Archives/edgar/data/000010290926000014/0000102909-26-000014-index.html
https://www.sec.gov/Archives/edgar/data/000023061126000006/0000230611-26-000006-index.html
https://www.sec.gov/Archives/edgar/data/000075383525000020/0000753835-25-000020-index.html
```

but the SEC returns:

![alt text](image.png)

Code used to download from my archive.

```python
from datamule import Portfolio

portfolio = Portfolio("deleted")

with open("missing_sgml.txt", "r", encoding="utf-8") as file:
    accession_numbers = [line.strip() for line in file if line.strip()]

portfolio.download_submissions(accession_numbers=accession_numbers,provider='datamule-sgml')
portfolio.decompress() # converts from datamule's batch tar format to normal folders
```
## Where did these files come from?

I started monitoring the SEC around November, 2024. Deleted Filings before that are from filings that made it into the SEC's [archive](https://www.sec.gov/Archives/edgar/Feed/). 

From that we can see that very few deleted filings make it into the daily archive. However, several a month are released to the public then deleted. Almost a thousand were deleted in July 2025. I'm not sure why. 

> Ballpark, 5,000 filings a day.

| Filing Month | Deletions |
|---|---|
| 2019-02 | 2 |
| 2024-07 | 1 |
| 2024-12 | 2 |
| 2025-03 | 5 |
| 2025-04 | 1 |
| 2025-05 | 2 |
| 2025-06 | 1 |
| 2025-07 | 965 |
| 2025-08 | 4 |
| 2025-09 | 5 |
| 2025-10 | 1 |
| 2025-11 | 2 |
| 2025-12 | 3 |
| 2026-01 | 6 |
| 2026-02 | 2 |
| 2026-03 | 30 |
| 2026-04 | 2 |
| 2026-05 | 7 |
 

To get metadata information, such as filing date.
```python
import csv
from pathlib import Path

from datamule import Sheet


BASE_DIR = Path(__file__).resolve().parent
INPUT_FILES = [
    BASE_DIR / "missing_sgml.txt",
    BASE_DIR / "missing_tar.txt",
]
OUTPUT_CSV = BASE_DIR / "missing_filings_lookup.csv"
BATCH_SIZE = 25_000

RETURN_COLS = [
    "accessionNumber",
    "cik",
    "submissionType",
    "filename",
    "reportDate",
    "detectedTime",
]


def read_accessions(paths: list[Path]) -> list[int]:
    accession_numbers: set[int] = set()

    for path in paths:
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


def main() -> None:
    sheet = Sheet("test")
    accession_numbers = read_accessions(INPUT_FILES)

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
                writer.writerow({col: row.get(col, "") for col in RETURN_COLS})

    print(f"wrote {OUTPUT_CSV.name}")


if __name__ == "__main__":
    main()
```

> Some issues with my detected_time tracking. Will be fixed in Cloud V3.
