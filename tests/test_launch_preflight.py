import runpy

import pytest

launch = runpy.run_path("launch-automation/prepare.py")


class Response:
    def __init__(self, url, status=200):
        self.url = url
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def geturl(self):
        return self.url


def test_launch_preflight_checks_every_public_destination():
    visited = []

    def open_page(url, timeout):
        visited.append(url)
        assert timeout == 10
        return Response(url)

    results = launch["check_public_pages"]("https://bergscope.com", open_page)
    assert visited == ["https://bergscope.com" + path for path in launch["PUBLIC_PATHS"]]
    assert all(status == 200 for status in results.values())


def test_launch_preflight_rejects_external_redirects():
    with pytest.raises(ValueError, match="Unexpected response"):
        launch["check_public_pages"]("https://bergscope.com", lambda *args, **kwargs: Response("https://other.example/"))


def test_campaign_copy_tags_channels_and_preserves_anchors_and_punctuation():
    template = "# Show HN\nVisit {{site}}/#sandbox.\n# LinkedIn\nVisit {{site}}/verify."
    copy = launch["campaign_copy"](template, "https://bergscope.com")
    assert "/?utm_source=hn&utm_medium=community&utm_campaign=launch#sandbox." in copy
    assert "/verify?utm_source=linkedin&utm_medium=community&utm_campaign=launch." in copy
