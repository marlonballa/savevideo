import pytest

from app.security import UrlRejected, validate_public_url


def fake_resolver(mapping):
    def resolve(host, port, *args, **kwargs):
        ip = mapping[host]
        family = 10 if ":" in ip else 2
        return [(family, 1, 6, "", (ip, 0))]

    return resolve


PUBLIC = fake_resolver({"www.instagram.com": "157.240.1.174", "evil.example": "10.0.0.5"})


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://www.instagram.com/x",
        "http://127.0.0.1/x",
        "http://[::1]/x",
        "http://169.254.169.254/latest/meta-data",
        "http://10.0.0.5/x",
        "https://evil.example/x",
        "https:///sem-host",
        "",
        "   ",
    ],
)
def test_rejects_unsafe_urls(url):
    with pytest.raises(UrlRejected) as exc:
        validate_public_url(url, resolver=PUBLIC)
    assert exc.value.user_message


def test_accepts_public_https_url():
    url = "https://www.instagram.com/reel/abc"
    assert validate_public_url(url, resolver=PUBLIC) == url
