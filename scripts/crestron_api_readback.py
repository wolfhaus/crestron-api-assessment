import csv
import getpass
import json
import os
import ssl
import sys
from datetime import datetime, timezone
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import (
    HTTPCookieProcessor, HTTPRedirectHandler, HTTPSHandler, ProxyHandler,
    Request, build_opener,
)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class ResponseTooLarge(OSError):
    pass


def configured_host():
    host = os.environ.get("CRESTRON_DEVICE_HOST", "").strip()
    if not host:
        raise SystemExit("Set CRESTRON_DEVICE_HOST to your lab device hostname or IP address.")
    parsed = urlsplit(f"https://{host}")
    if parsed.netloc != host or parsed.username is not None or not parsed.hostname:
        raise SystemExit("Use a hostname or IP address without a scheme, path, or credentials.")
    return host


def device_request(address):
    origin = f"https://{address}"
    # Direct connection to the fixed lab IP with the device's self-signed TLS.
    opener = build_opener(
        ProxyHandler({}), NoRedirect(), HTTPCookieProcessor(CookieJar()),
        HTTPSHandler(context=ssl._create_unverified_context()),
    )

    def request(path, data=None, referer=origin):
        headers = {"Referer": referer}
        if data is not None:
            headers["Origin"] = origin
            headers["X-Requested-With"] = "XMLHttpRequest"
        try:
            response = opener.open(Request(origin + path, data, headers), timeout=8)
        except HTTPError as error:
            response = error
        with response:
            limit = 2 * 1024 * 1024
            body = response.read(limit + 1)
            if len(body) > limit:
                raise ResponseTooLarge("Response exceeds 2 MiB")
            return response.code, response.headers.get("Content-Type", ""), body

    return request


def read_device(model, address, password):
    origin = f"https://{address}"
    request = device_request(address)
    properties = [("DeviceInfo", name) for name in (
        "Model", "DeviceVersion", "PufVersion", "RebootReason",
    )] + [("Ethernet", "HostName")]
    if model == "TS-1070":
        properties.extend([
            ("Display", "Lcd", "Brightness"),
            ("Display", "Audio", "IsMuted"),
            ("SnmpConfiguration", "IsEnabled"),
            ("SnmpConfiguration", "IsTrapSupportEnabled"),
            ("SnmpConfiguration", "IsAllowAllManagersEnabled"),
            ("SystemClock", "Ntp", "IsEnabled"),
            ("SystemClock", "Sntp", "IsEnabled"),
        ])
    login_path = "/userlogin.html"
    stage = "Login page"
    rows = []
    try:
        status, _, _ = request(login_path)
        rows.append(("GET", login_path, status, "", stage))
        stage = "Login"
        form = urlencode({"login": "admin", "passwd": password}).encode()
        status, _, _ = request(login_path, form, origin + login_path)
        rows.append(("POST", login_path, status, "", stage))
        if status not in (200, 302, 303):
            return rows
        try:
            for keys in properties:
                path = "/Device/" + "/".join(keys)
                try:
                    status, content_type, body = request(path)
                except (URLError, OSError) as error:
                    rows.append(("GET", path, "", "", type(error).__name__))
                    continue
                value = ""
                note = ""
                if status == 200:
                    try:
                        result = json.loads(body)["Device"]
                        for key in keys:
                            result = result[key]
                        if isinstance(result, (str, int, float, bool)):
                            value = str(result)[:160]
                    except (ValueError, TypeError, KeyError):
                        pass
                if not value:
                    note = f"Expected scalar field absent ({content_type.split(';')[0]})"
                rows.append(("GET", path, status, value, note))
        finally:
            stage = "Logout"
            status, _, _ = request("/logout")
            rows.append(("GET", "/logout", status, "", stage))
    except (URLError, OSError) as error:
        rows.append(("", "", "", "", f"{stage}: {type(error).__name__}"))
    return rows


def main():
    model = sys.argv[1]
    if model not in ("CP4N", "TS-1070"):
        raise SystemExit("Choose CP4N or TS-1070.")
    rows = read_device(model, configured_host(), getpass.getpass("Lab password: "))
    path = Path("outputs") / f"{model}_API_READBACK_2026-12-17.csv"
    empty = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        if empty:
            writer.writerow(["utc", "device", "method", "path", "http_status", "value", "note"])
        timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        for method, endpoint, status, value, note in rows:
            if value.startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
                value = "'" + value
            writer.writerow([timestamp, model, method, endpoint, status, value, note])
    print(path)


if __name__ == "__main__":
    main()
