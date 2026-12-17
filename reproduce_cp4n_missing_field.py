#!/usr/bin/env python3
"""Display two authenticated, read-only CresNext responses in a terminal."""

import argparse
import getpass
import json
import ssl
from http.cookiejar import CookieJar
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import (
    HTTPCookieProcessor,
    HTTPRedirectHandler,
    HTTPSHandler,
    ProxyHandler,
    Request,
    build_opener,
)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin", help="Controller HTTPS origin, e.g. https://cp4n.example")
    parser.add_argument("--username", default="admin")
    trust = parser.add_mutually_exclusive_group()
    trust.add_argument("--ca-file", help="CA or trusted device certificate in PEM format")
    trust.add_argument("--insecure", action="store_true", help="Accept unverified TLS on the isolated lab LAN")
    options = parser.parse_args()
    url = urlsplit(options.origin)
    if (url.scheme != "https" or not url.hostname or url.username is not None
            or url.path not in ("", "/") or url.query or url.fragment):
        parser.error("Use an HTTPS origin with no credentials, path, query, or fragment")
    origin = f"https://{url.netloc}"
    context = ssl.create_default_context(cafile=options.ca_file)
    if options.insecure:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE

    client = build_opener(ProxyHandler({}), HTTPSHandler(context=context),
                          HTTPCookieProcessor(CookieJar()), NoRedirect())

    def request(path, form=None):
        headers = {"Referer": origin}
        if form is not None:
            headers.update({"Origin": origin, "Referer": origin + path,
                            "X-Requested-With": "XMLHttpRequest"})
        try:
            response = client.open(Request(origin + path, form, headers), timeout=10)
        except HTTPError as error:
            response = error
        with response:
            return response.code, response.read(32769)

    def show(path, keys):
        status, body = request(path)
        print(f"\nGET {path}\nHTTP {status}")
        if len(body) > 32768:
            print("Response exceeded the 32 KiB terminal display limit.")
            return status, False
        try:
            data = json.loads(body)
        except (ValueError, UnicodeError):
            print(f"Non-JSON response ({len(body)} bytes).")
            return status, False
        print(json.dumps(data, indent=2))
        node = data
        for key in keys:
            if not isinstance(node, dict) or key not in node:
                print("Expected field: absent")
                return status, False
            node = node[key]
        print("Expected field: present")
        return status, True

    try:
        request("/userlogin.html")
        password = getpass.getpass("Controller password: ")
        login_status, _ = request("/userlogin.html", urlencode({
            "login": options.username, "passwd": password,
        }).encode())
        del password
        if login_status not in (200, 302, 303):
            print(f"Login request returned HTTP {login_status}.")
            return 1
        try:
            status, present = show("/Device/DeviceInfo/DeviceVersion", ("Device", "DeviceInfo", "DeviceVersion"))
            if status != 200 or not present:
                print("Control read failed. The test result would be inconclusive.")
                return 1
            status, present = show("/Device/SystemClock/TimeZoneString", ("Device", "SystemClock", "TimeZoneString"))
            if status != 200:
                print("Different result: the test request returned a non-200 status.")
                return 1
            print("Different result: the field was returned." if present
                  else "Reproduced: HTTP 200 with the expected field absent.")
            return 0
        finally:
            try:
                request("/logout")
            except OSError:
                print("The logout request did not complete.")
    except (OSError, URLError) as error:
        print(f"Connection failed: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
