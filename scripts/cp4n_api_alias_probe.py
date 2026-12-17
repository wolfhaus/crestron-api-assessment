import csv
import getpass
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode

from cp4n_api_recheck import MISSING, RESULTS, fetch, first
from crestron_api_readback import configured_host, device_request

model = sys.argv[1] if len(sys.argv) > 1 else "CP4N"
address = configured_host()
results = {
    "CP4N": RESULTS,
    "TS-1070": Path("outputs/TS-1070_API_READBACK_2026-12-17.csv"),
}[model]
request = device_request(address)
password = getpass.getpass("Lab password: ")
request("/userlogin.html")
request("/userlogin.html", urlencode({"login": "admin", "passwd": password}).encode(),
        f"https://{address}/userlogin.html")
del password
parent = ["Device", "CertificateStore"]
try:
    _, aggregate, _ = fetch(request, parent)
    actual, value, renamed = first(aggregate, parent + ["WebSocket"])
    if value is not MISSING:
        for part in dict.fromkeys(["WebSocket", actual[-1]]):
            for suffix in ([], ["MaxEntries"], ["IsCsrSupported"], ["Certificates"]):
                keys = parent + [part] + suffix
                status, document, _ = fetch(request, keys)
                has = first(document, keys)[1] is not MISSING
                with results.open("a", newline="", encoding="utf-8") as output:
                    csv.writer(output).writerow([
                        datetime.now(timezone.utc).isoformat(timespec="seconds"), model, "GET",
                        "/" + "/".join(keys), status, "",
                        f"Alias check: field returned={has}",
                    ])
                print(f"{'/'.join(keys)}: HTTP {status}, field returned={has}")
    for store in ("Root", "Intermediate"):
        base = parent + [store, "Certificates"]
        _, whole, _ = fetch(request, base)
        actual, val, _ = first(whole, base + ["CertificateObject", "Name"])
        if val is MISSING:
            print(store, "no named certificate entry")
            continue
        key = actual[-2]
        if not re.fullmatch(r"[A-Za-z0-9_.:\- ]+", key):
            print(store, "entry key requires escaping; comparison unavailable")
            continue
        for mode, safe in (("encoded", ""), ("literal_colon", ":")):
            path = "/" + "/".join(quote(part, safe=safe) for part in actual)
            code, _, body = request(path)
            try:
                decoded = json.loads(body)
            except ValueError:
                decoded = MISSING
            match = first(decoded, actual)[1] is not MISSING
            with results.open("a", newline="", encoding="utf-8") as output:
                csv.writer(output).writerow([
                    datetime.now(timezone.utc).isoformat(timespec="seconds"), model, "GET",
                    "/" + "/".join(base + ["CertificateObject", "Name"]), code, "",
                    f"Alias check: {mode}, requested name returned={match}",
                ])
            print(store, mode, f"HTTP {code}, name returned={match}")
finally:
    request("/logout")
