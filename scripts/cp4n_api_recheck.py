"""Recheck anomalous GET results without exporting response bodies or keys."""
import csv
import getpass
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode

from cp4n_api_audit import CHECKPOINT, PLACEHOLDERS, RESULTS
from crestron_api_readback import configured_host, device_request

MISSING = object()


def placeholder(part):
    return part in PLACEHOLDERS or part.startswith("<")


def fetch(request, parts):
    path = "/" + "/".join(quote(part, safe="") for part in parts)
    try:
        status, _, body = request(path)
    except OSError as error:
        return "", MISSING, type(error).__name__
    try:
        return status, json.loads(body), ""
    except (ValueError, UnicodeError):
        return status, MISSING, "response was not JSON"


def candidates(node, parts):
    if not parts:
        yield (), node, False
        return
    part, *rest = parts
    if isinstance(node, dict):
        if placeholder(part):
            entries = node.items()
        elif part in node:
            entries = [(part, node[part])]
        else:
            entries = [(key, value) for key, value in node.items()
                       if key.casefold() == part.casefold()]
    elif isinstance(node, list):
        if placeholder(part):
            entries = ((str(index), value) for index, value in enumerate(node))
        elif part.isdecimal() and int(part) < len(node):
            entries = [(part, node[int(part)])]
        else:
            return
    else:
        return
    for key, value in entries:
        for suffix, result, renamed in candidates(value, rest):
            yield (key, *suffix), result, renamed or (key != part and not placeholder(part))


def first(document, parts):
    return next(candidates(document, parts), ((), MISSING, False))


def main():
    model = sys.argv[1] if len(sys.argv) > 1 else "CP4N"
    address = configured_host()
    results = {
        "CP4N": RESULTS,
        "TS-1070": Path("outputs/TS-1070_API_READBACK_2026-12-17.csv"),
    }[model]
    with results.open(newline="", encoding="utf-8") as output:
        prior = [row for row in csv.DictReader(output) if row["note"].startswith("Catalog audit:")]
    if len(prior) != len({row["path"] for row in prior}):
        raise ValueError("Expected exactly one initial audit row per path")
    anomalies = [row for row in prior if not row["note"].startswith("Catalog audit: Field returned")]
    request = device_request(address)
    password = getpass.getpass("Lab password: ")
    request("/userlogin.html")
    request("/userlogin.html", urlencode({"login": "admin", "passwd": password}).encode(),
            f"https://{address}/userlogin.html")
    del password
    parents = {}
    counts = Counter()

    def check_control():
        status, document, _ = fetch(request, CHECKPOINT)
        if status != 200 or first(document, CHECKPOINT)[1] != model:
            raise RuntimeError(f"{model} authenticated control read failed")

    try:
        check_control()
        with results.open("a", newline="", encoding="utf-8") as output:
            writer = csv.writer(output)
            for index, row in enumerate(anomalies, 1):
                parts = row["path"].strip("/").split("/")
                parent_hit = first(MISSING, parts)
                parent_found = False
                for length in range(len(parts) - 1, 1, -1):
                    parent = tuple(parts[:length])
                    if any(map(placeholder, parent)):
                        continue
                    if parent not in parents:
                        parents[parent] = fetch(request, parent)
                        time.sleep(0.06)
                    status, document, _ = parents[parent]
                    if status == 200:
                        parent_found |= first(document, parent)[1] is not MISSING
                        parent_hit = first(document, parts)
                        if parent_hit[1] is not MISSING:
                            break
                if any(map(placeholder, parts)):
                    concrete = parent_hit[0]
                    if not concrete:
                        # Resolve a real entry even if its parent omitted the target field.
                        pivot = next(i for i, key in enumerate(parts) if placeholder(key))
                        prefix = tuple(parts[:pivot])
                        _, collection_doc, _ = parents.get(prefix, ("", MISSING, ""))
                        candidate = first(collection_doc, parts[:pivot + 1])
                        if candidate[1] is not MISSING and not any(map(placeholder, parts[pivot + 1:])):
                            concrete = candidate[0] + tuple(parts[pivot + 1:])
                else:
                    concrete = parts
                status = ""
                if not concrete:
                    note = "Template unresolved after checking parent objects"
                else:
                    status, document, error = fetch(request, concrete)
                    _, direct, renamed = first(document, concrete)
                    if status == 200 and direct is not MISSING:
                        note = "Direct GET returned the field with different casing" if renamed else "Direct GET returned the field"
                    elif parent_hit[1] is not MISSING:
                        note = ("Field available through parent GET only" if status == 200 and not error
                                else "Parent GET returned field; direct GET failed")
                    elif error:
                        note = error
                    else:
                        if status == 200:
                            note = ("Direct and parent responses omitted the requested field" if parent_found
                                    else "Direct response omitted the field; parent object not verified")
                        else:
                            note = f"HTTP {status}"
                    time.sleep(0.06)
                writer.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                 model, "GET", row["path"], status, "", "Catalog recheck: " + note])
                counts[note] += 1
                if index % 50 == 0:
                    output.flush()
                    check_control()
                    print(f"Rechecked {index}/{len(anomalies)} paths", flush=True)
        check_control()
        print(f"Rechecked {len(anomalies)} paths: {dict(counts)}", flush=True)
    finally:
        request("/logout")


if __name__ == "__main__":
    main()
