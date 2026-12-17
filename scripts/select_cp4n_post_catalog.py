"""Create the POST-capable subset of the generated 4-Series catalog."""

import csv
from pathlib import Path


def main():
    outputs = Path("outputs")
    with (outputs / "4_SERIES_CRESNEXT_ENDPOINTS.csv").open(newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        with (outputs / "CP4N_CRESNEXT_POST_ENDPOINTS.csv").open("w", newline="", encoding="utf-8") as destination:
            writer = csv.DictWriter(destination, fieldnames=reader.fieldnames)
            writer.writeheader()
            writer.writerows(row for row in reader if "POST" in row["method"])


if __name__ == "__main__":
    main()
