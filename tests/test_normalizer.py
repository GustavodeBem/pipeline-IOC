import pytest

from ioc_pipeline.normalizer import InvalidIocError, defang, normalize


@pytest.mark.parametrize(
    ("raw", "type_", "value"),
    [
        ("hxxp://Evil[.]com/Path?Q=A#frag", "url", "http://evil.com/Path?Q=A"),
        ("hxxps[://]evil[.]com", "url", "https://evil.com/"),
        ("http://evil.com:80/a", "url", "http://evil.com/a"),
        ("http://evil.com:8080/a", "url", "http://evil.com:8080/a"),
        ("http://user:Pw@Evil.com/a", "url", "http://user:Pw@evil.com/a"),
        ("http://[2606:4700:4700::1111]:81/", "url", "http://[2606:4700:4700::1111]:81/"),
        (" EVIL[dot]com. ", "domain", "evil.com"),
        ("münchen.de", "domain", "xn--mnchen-3ya.de"),
        ("8[.]8[.]8[.]8", "ipv4", "8.8.8.8"),
        ("2606:4700:4700:0:0:0:0:1111", "ipv6", "2606:4700:4700::1111"),
        ("A" * 32, "md5", "a" * 32),
        ("B" * 40, "sha1", "b" * 40),
        ("C" * 64, "sha256", "c" * 64),
    ],
)
def test_normalize(raw, type_, value):
    result = normalize(raw)
    assert (result.type, result.value) == (type_, value)


@pytest.mark.parametrize(
    "raw",
    [
        "", "localhost", "999.1.1.1", "192.168.0.1", "127.0.0.1", "http://10.0.0.1/a",
        "http://", "http://evil.com:99999/", "http://[::1", "javascript://evil.com/",
        "evil.com\nfalso", "-evil.com", "a" * 9000,
    ],
)
def test_rejects_invalid(raw):
    with pytest.raises(InvalidIocError):
        normalize(raw)


def test_defang_round_trip():
    url = "http://evil.com/a"
    assert defang(url) == "hxxp://evil[.]com/a"
    assert normalize(defang(url)).value == url
