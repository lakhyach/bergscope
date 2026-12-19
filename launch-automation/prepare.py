"""Build launch assets locally and optionally open one native submission surface."""
import argparse
import json
import os
import re
import webbrowser
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import urlopen

CHANNELS = {
    "hn": "https://news.ycombinator.com/submit",
    "reddit": "https://www.reddit.com/r/dataengineering/submit",
    "iceberg": "https://iceberg.apache.org/community/",
    "producthunt": "https://www.producthunt.com/posts/new",
    "x": "https://twitter.com/intent/tweet",
    "linkedin": "https://www.linkedin.com/feed/",
    "alternativeto": "https://alternativeto.net/",
    "betalist": "https://betalist.com/submit",
    "g2": "https://sell.g2.com/",
}

PUBLIC_PATHS = ("/", "/#sandbox", "/reports/polaris", "/reports/versioning", "/verify", "/pricing")


def check_public_pages(site, opener=urlopen):
    """Check the actual destinations used in launch copy without publishing anything."""
    results = {}
    for path in PUBLIC_PATHS:
        with opener(site + path, timeout=10) as response:
            if response.status != 200 or urlsplit(response.geturl()).hostname != urlsplit(site).hostname:
                raise ValueError(f"Unexpected response for {path}")
            results[path] = response.status
    return results


def campaign_copy(template, site):
    """Tag each channel's links so consented analytics can distinguish referrals."""
    headings = {"Show HN": "hn", "r/dataengineering": "reddit", "Apache Iceberg community": "iceberg",
                "Product Hunt": "producthunt", "X": "x", "LinkedIn": "linkedin",
                "Developer directories": "directories"}
    channel = "general"
    lines = []
    for line in template.replace("{{site}}", site).splitlines():
        if line.startswith("# "):
            channel = headings.get(line[2:].strip(), "general")
        # Only rewrite our own URLs, preserving anchors and any existing query parameters.
        def tag(match, channel=channel):
            raw = match.group()
            url = raw.rstrip(".,;)")
            suffix = raw[len(url):]
            parsed = urlsplit(url)
            query = dict(parse_qsl(parsed.query))
            query.update(utm_source=channel, utm_medium="community", utm_campaign="launch")
            return urlunsplit(parsed._replace(query=urlencode(query))) + suffix
        line = re.sub(re.escape(site) + r"(?=[/#?\s]|$)[^\s]*", tag, line)
        lines.append(line)
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", required=True)
    parser.add_argument("--out", type=Path, default=Path("launch-output"))
    parser.add_argument("--open-submission", choices=CHANNELS)
    args = parser.parse_args()
    site = args.site.rstrip("/")
    parsed = urlsplit(site)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment
            or parsed.hostname.endswith((".invalid", ".localhost"))):
        parser.error("Enter a public HTTPS origin")
    args.out.mkdir(exist_ok=True, parents=True)
    copy = campaign_copy(Path(__file__).with_name("channel-copy.md").read_text(encoding="utf-8"), site)
    (args.out / "CHANNEL_COPY.md").write_text(copy, encoding="utf-8")
    (args.out / "submissions.json").write_text(json.dumps(
        {key: {"url": url, "status": "staged", "product": site} for key, url in CHANNELS.items()}, indent=2),
        encoding="utf-8")
    if args.open_submission:
        if os.environ.get("LEDGER_LAUNCH_EXECUTE") != "1":
            parser.error("Submission mode requires LEDGER_LAUNCH_EXECUTE=1")
        try:
            check_public_pages(site)
        except (OSError, ValueError) as exc:
            parser.error(f"Public deployment did not pass preflight: {exc}")
        url = CHANNELS[args.open_submission]
        if args.open_submission == "x":
            url += "?" + urlencode({"text": f"See what survived an Iceberg purge: {site}/#sandbox"})
        webbrowser.open(url)
    print(f"Prepared launch drafts in {args.out}")


if __name__ == "__main__":
    main()
