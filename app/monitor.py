import http.client
import ipaddress
import os
import socket
from time import perf_counter
from urllib.parse import urlsplit

METADATA = {"169.254.169.254", "169.254.170.2", "100.100.100.200", "fd00:ec2::254"}


def validate_url(url):
    if not url or any(ord(c) < 33 or c == "\\" for c in url):
        raise ValueError("URL contains whitespace, control characters or a backslash")
    address = urlsplit(url)
    if (address.scheme not in {"http", "https"} or not address.hostname
            or address.username is not None or address.password is not None or address.fragment):
        raise ValueError("Use an HTTP(S) URL without credentials or a fragment")
    if "%" in address.hostname or address.port == 0:
        raise ValueError("Invalid host or port")
    return address


def resolve_target(address):
    host = address.hostname
    port = address.port or (443 if address.scheme == "https" else 80)
    test_allowed = f"{host}:{port}" == os.getenv("TEST_TARGET")
    answers = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    candidates = []
    for _, _, _, _, endpoint in answers:
        ip = ipaddress.ip_address(endpoint[0])
        ip = getattr(ip, "ipv4_mapped", None) or ip
        if (str(ip) in METADATA or ip.is_loopback or ip.is_link_local
                or ip.is_multicast or ip.is_unspecified or ip.is_reserved
                or getattr(ip, "sixtofour", None) is not None
                or getattr(ip, "teredo", None) is not None
                or ip in ipaddress.ip_network("64:ff9b::/96")
                or ip in ipaddress.ip_network("64:ff9b:1::/48")
                or (not ip.is_global and not test_allowed)):
            raise ValueError("Target resolves to a blocked address")
        candidates.append(str(ip))
    if not candidates:
        raise OSError("DNS returned no addresses")
    return candidates[0], port


def check(url):
    start = perf_counter()
    connection = None
    code = None
    error = None
    try:
        address = validate_url(url)
        ip, port = resolve_target(address)
        connection_type = http.client.HTTPSConnection if address.scheme == "https" else http.client.HTTPConnection
        connection = connection_type(address.hostname, port, timeout=3)
        # Keep the original hostname for Host and TLS validation, but dial the validated IP.
        connection._create_connection = lambda _target, timeout, source: socket.create_connection(
            (ip, port), timeout, source
        )
        target = address.path or "/"
        if address.query:
            target += "?" + address.query
        connection.request("GET", target, headers={"User-Agent": "CSCI5253-Uptime/1.0"})
        response = connection.getresponse()
        code = response.status
        status = "UP" if 200 <= code < 400 else "HTTP_ERROR"
        if status == "HTTP_ERROR":
            error = f"HTTP {code}"
    except (ValueError, OSError, http.client.HTTPException) as exc:
        status = "DOWN"
        error = f"{type(exc).__name__}: {exc}"
    finally:
        if connection is not None:
            connection.close()
    return dict(status=status, status_code=code, error_message=error,
                response_time_ms=round((perf_counter() - start) * 1000, 2))
