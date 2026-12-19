# Launch staging

Everything here can be assembled locally. `python launch-automation/prepare.py --site https://bergscope.com --out launch-output` fills the channel drafts and writes a submission manifest. The live master switch is `LEDGER_LAUNCH_EXECUTE=1` plus `--open-submission CHANNEL`. This opens the selected channel's native submission surface after checking the public pages linked in the drafts. Publication remains in the native workflow. A live deploy, signup announcement, paid charge or automated cold contact is outside this staging script.

Use individually approved copy. HN and subreddit threads reward a working demo and first-person technical experience. Follow [Show HN](https://news.ycombinator.com/showhn.html), [r/dataengineering rules](https://www.reddit.com/r/dataengineering/about/rules/), [Apache Iceberg community channels](https://iceberg.apache.org/community/), and [Product Hunt launch guidance](https://www.producthunt.com/launch). Avoid engagement manipulation, mass DMs, and parallel duplicate submissions. Treat the Apache Iceberg community channel as a discussion, and disclose the relationship to the tool.

## Visual package

Capture the sandbox hero at 1440×1000 and the Polaris sample with Findings and Lineage selected. Use the native browser capture without real customer paths. Use the public dynamic 1200×630 preview at `/og/polaris` and synthetic report JSON, executive PDF and ZIP as supporting assets. A short demo should show a survivor, a clean case, and signature verification. The Bergscope mark combines Iceberg strata with a lineage path. Bergscope is independent of the Apache Software Foundation and cloud providers.

The checked-in [launch preview](assets/social.png), [demo screenshot](assets/findings.png), [sample proof](assets/proof.json), and [executive workpaper](assets/workpaper.pdf) came from the locally running stack. Regenerate them with `node launch-automation/capture.mjs launch-automation/assets` after starting Compose and installing the Playwright browser.
