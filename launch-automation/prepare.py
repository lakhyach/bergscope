"""Build launch assets locally and optionally open one native submission surface."""
import argparse
import json
import os
import webbrowser
from pathlib import Path
from urllib.parse import urlencode, urlsplit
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", required=True)
    parser.add_argument("--out", type=Path, default=Path("launch-output"))
    parser.add_argument("--open-submission", choices=CHANNELS)
    args = parser.parse_args()
    site = args.site.rstrip("/")
    parsed = urlsplit(site)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.query or parsed.fragment:
        parser.error("Enter a public HTTPS origin")
    args.out.mkdir(exist_ok=True, parents=True)
    copy = Path(__file__).with_name("channel-copy.md").read_text(encoding="utf-8").replace("{{site}}", site)
    (args.out / "CHANNEL_COPY.md").write_text(copy, encoding="utf-8")
    (args.out / "submissions.json").write_text(json.dumps(
        {key: {"url": url, "status": "staged", "product": site} for key, url in CHANNELS.items()}, indent=2),
        encoding="utf-8")
    if args.open_submission:
        if os.environ.get("LEDGER_LAUNCH_EXECUTE") != "1":
            parser.error("Submission mode requires LEDGER_LAUNCH_EXECUTE=1")
        if parsed.hostname.endswith(".invalid"):
            parser.error("Use the live deployment origin")
        for path in ("/", "/api/demo/polaris", "/og/polaris"):
            with urlopen(site + path, timeout=10) as response:
                if response.status != 200:
                    parser.error("The public deployment did not pass preflight")
        url = CHANNELS[args.open_submission]
        if args.open_submission == "x":
            url += "?" + urlencode({"text": f"See what survived an Iceberg purge: {site}/#sandbox"})
        webbrowser.open(url)
    print(f"Prepared launch drafts in {args.out}")


if __name__ == "__main__":
    main()
