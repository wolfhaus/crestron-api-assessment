"""Exercise documented CresNext reads against either authorized lab device."""
import csv
import getpass
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode

from crestron_api_readback import configured_host, device_request

CATALOG = Path("outputs/4_SERIES_CRESNEXT_ENDPOINTS.csv")
RESULTS = Path("outputs/CP4N_API_READBACK_2026-12-17.csv")
PLACEHOLDERS = {"x", "CertificateObject", "AdaptersObject", "EntryObject", "ServersEntry"}
CHECKPOINT = ["Device", "DeviceInfo", "Model"]
VERSION = ["Device", "DeviceInfo", "DeviceVersion"]


def lookup(request, parts):
    url = "/" + "/".join(quote(part, safe="") for part in parts)
    try:
        status, _, body = request(url)
    except OSError as error:
        return "", None, type(error).__name__
    if status != 200:
        return status, None, f"HTTP {status}"
    try:
        node = json.loads(body)
    except (ValueError, UnicodeError):
        return status, None, "No JSON response"
    try:
        for part in parts:
            if isinstance(node, list):
                node = node[int(part)]
            else:
                node = node[part]
    except (KeyError, IndexError, TypeError, ValueError):
        return status, None, "JSON omitted the requested field"
    return status, node, f"Field returned ({type(node).__name__})"


def resolve(request, parts, collections):
    concrete = []
    for part in parts:
        if part not in PLACEHOLDERS and not part.startswith("<"):
            concrete.append(part)
            continue
        parent = tuple(concrete)
        if parent not in collections:
            status, value, note = lookup(request, concrete)
            if isinstance(value, dict):
                key = next((key for key, item in value.items() if isinstance(item, (dict, list))), None)
            elif isinstance(value, list):
                key = next((str(i) for i, item in enumerate(value) if isinstance(item, (dict, list))), None)
            else:
                key = None
            collections[parent] = key, status, note
        key, status, note = collections[parent]
        if key is None:
            return None, f"Template unresolved; collection read: {note}"
        concrete.append(key)
    return concrete, ""


def main():
    model = sys.argv[1] if len(sys.argv) > 1 else "CP4N"
    address = configured_host()
    catalog_path, results, version = {
        "CP4N": (CATALOG, RESULTS, "2.8006.00323"),
        "TS-1070": (Path("outputs/70_SERIES_CRESNEXT_ENDPOINTS.csv"),
                    Path("outputs/TS-1070_API_READBACK_2026-12-17.csv"), "3.003.0029"),
    }[model]
    with catalog_path.open(newline="") as catalog:
        paths = list(dict.fromkeys(row["documented_path"] for row in csv.DictReader(catalog)
                                   if "GET" in row["method"] or row["method"] == "Read"))
    password = getpass.getpass("Lab password: ")
    request = device_request(address)
    login_path = "/userlogin.html"
    request(login_path)
    request(login_path, urlencode({"login": "admin", "passwd": password}).encode(),
            f"https://{address}" + login_path)
    collections = {}
    counts = Counter()
    try:
        if lookup(request, CHECKPOINT)[1] != model or lookup(request, VERSION)[1] != version:
            raise RuntimeError(f"{model} model and firmware checkpoint failed")
        with results.open("a", newline="", encoding="utf-8") as output:
            writer = csv.writer(output)
            for index, path in enumerate(paths, 1):
                parts = path.strip("/").split("/")
                concrete, note = resolve(request, parts, collections)
                if concrete is None:
                    status = ""
                    category = "template unresolved"
                else:
                    status, _, note = lookup(request, concrete)
                    category = note
                    time.sleep(0.08)
                timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
                writer.writerow([timestamp, model, "GET", path, status, "",
                                 "Catalog audit: " + note])
                counts[category] += 1
                if index % 50 == 0:
                    output.flush()
                    print(f"Recorded {index}/{len(paths)} paths", flush=True)
                    if lookup(request, CHECKPOINT)[1] != model:
                        raise RuntimeError(f"{model} API checkpoint failed during the audit")
        print(f"Recorded {len(paths)} paths: {dict(counts)}", flush=True)
    finally:
        request("/logout")


if __name__ == "__main__":
    main()
