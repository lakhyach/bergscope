"""Notify IndexNow about explicitly selected public Bergscope URLs after deployment."""
import argparse
import json
import subprocess
import urllib.request
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit

ORIGIN = "https://bergscope.com"
KEY = "682cc1ae11bf41728cd44798a6696b6c"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("urls", nargs="*", help="Public canonical URLs to notify")
    parser.add_argument("--sitemap", action="store_true", help="Submit all URLs in the live sitemap once")
    parser.add_argument("--changed", action="store_true", help="Notify changed public pages in the release commit")
    args = parser.parse_args()
    if args.changed:
        paths = subprocess.check_output(
            ["git", "diff", "--name-only", "HEAD^", "HEAD", "--", "apps/web/app"],
            text=True).splitlines()
        urls = []
        for path in paths:
            if path == "apps/web/app/layout.tsx":
                urls.append(ORIGIN + "/")
            elif path.startswith("apps/web/app/") and path.endswith("/page.tsx"):
                route = path.removeprefix("apps/web/app/").removesuffix("/page.tsx")
                if not any(part.startswith(("[", "(")) for part in route.split("/")):
                    urls.append(ORIGIN + "/" + route)
            elif path == "apps/web/app/page.tsx":
                urls.append(ORIGIN + "/")
        if not urls:
            print("No public page changes to notify")
            return
    elif args.sitemap:
        with urllib.request.urlopen(ORIGIN + "/sitemap.xml", timeout=30) as response:
            root = ET.fromstring(response.read())
        urls = [node.text for node in root.findall("{*}url/{*}loc") if node.text]
    else:
        urls = args.urls
    if not urls or len(urls) > 10000 or any(
        urlsplit(url).scheme != "https" or urlsplit(url).netloc != "bergscope.com"
        or urlsplit(url).path.startswith(("/api/", "/workspace")) for url in urls
    ):
        parser.error("Supply valid public HTTPS bergscope.com URLs")
    body = json.dumps({"host": "bergscope.com", "key": KEY, "urlList": sorted(set(urls))}).encode()
    request = urllib.request.Request("https://api.indexnow.org/indexnow", data=body,
                                     headers={"Content-Type": "application/json; charset=utf-8"})
    with urllib.request.urlopen(request, timeout=30) as response:
        print(f"IndexNow HTTP {response.status}; {len(set(urls))} URLs notified")


if __name__ == "__main__":
    main()
