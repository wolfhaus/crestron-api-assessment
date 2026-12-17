"""Index factual property metadata from Crestron's published SDK tables."""
import csv
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from pathlib import Path
from urllib.request import urlopen

HOST = "https://sdkcon78221.crestron.com/sdk/"


def fetch(url):
    with urlopen(url, timeout=20) as response:
        return response.read().decode("utf-8-sig")


def clean(html):
    return " ".join(unescape(re.sub(r"<[^>]+>", "", html)).split())


def catalog_topic(base, topic):
    _, path, title = topic
    source = base + path
    document = fetch(source)
    records = []
    for table in re.findall(r"<table\b[^>]*>(.*?)</table>", document, flags=re.S):
        headings = [clean(cell) for cell in re.findall(r"<th\b[^>]*>(.*?)</th>", table, flags=re.S)]
        if not {"Property Name", "Parent Path"}.issubset(headings):
            continue
        for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", table, flags=re.S):
            cells = [clean(cell) for cell in re.findall(r"<td\b[^>]*>(.*?)</td>", row, flags=re.S)]
            if not cells:
                continue
            if len(cells) != len(headings):
                raise ValueError((title, headings, cells))
            data = dict(zip(headings, cells))
            name, parent = data["Property Name"], data["Parent Path"]
            uri = parent.rstrip("/") + "/" + name if parent.startswith("/") else ""
            records.append((title, uri, data.get("Methods", data.get("Method", "")),
                            data.get("Type", ""), data.get("Version", ""), parent, name, source))
    if not records:
        raise ValueError(f"No property rows found in {source}")
    return records


def build_catalog(sdk, filename):
    base = HOST + sdk
    toc = fetch(base + "/Data/Tocs/TP_TOC_Chunk0.js")
    topics = [(int(index), path, title) for path, index, title in re.findall(
        r"'(/Content/Topics/Objects[^']+)'\s*:\s*\{i:\[(\d+)\],t:\['([^']+)'\]", toc
    )]
    if not topics:
        raise ValueError("No object pages found in the vendor's table of contents")
    with ThreadPoolExecutor(max_workers=8) as pool:
        records = [row for topic in pool.map(lambda topic: catalog_topic(base, topic), sorted(topics)) for row in topic]
    with (Path("outputs") / filename).open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(["object", "documented_path", "method", "type", "object_version",
                         "parent_path", "property", "source"])
        writer.writerows(records)
    print(sdk, len(topics), len(records), Counter(row[2] for row in records))
    print("Non-path rows:", [(r[0],r[5],r[6]) for r in records if not r[1]])
    print("Repeated paths:", [(k,n) for k,n in Counter(r[1] for r in records).items() if k and n>1])


if __name__ == "__main__":
    build_catalog("4-Series-API", "4_SERIES_CRESNEXT_ENDPOINTS.csv")
    build_catalog("TSW-70-API", "70_SERIES_CRESNEXT_ENDPOINTS.csv")
