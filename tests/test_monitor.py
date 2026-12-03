import socket

import pytest

from app.monitor import check, resolve_target, validate_url


@pytest.mark.parametrize("url", ["file:///etc/passwd", "https://a:b@example.com", "http://example.com:0"])
def test_invalid_url(url):
    with pytest.raises(ValueError):
        validate_url(url)


@pytest.mark.parametrize("host", ["127.0.0.1", "169.254.169.254", "10.0.0.1", "[::1]", "[::ffff:127.0.0.1]"])
def test_blocked_address(host):
    with pytest.raises(ValueError, match="blocked"):
        resolve_target(validate_url(f"http://{host}/"))


def test_dns_failure_is_result(monkeypatch):
    def fail(*args, **kwargs):
        raise socket.gaierror("simulated DNS failure")
    monkeypatch.setattr(socket, "getaddrinfo", fail)
    assert check("http://example.test/")["status"] == "DOWN"
