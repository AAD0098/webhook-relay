"""Verify webhook authenticity and freshness before decoding a request.

The sender sets X-Timestamp to decimal Unix seconds and X-Signature-256 to
sha256=<hex digest>. Sign the ASCII timestamp, a period and the exact body
bytes together. Pass headers before any duplicate values are discarded.
Within the freshness window, consumers still need idempotent event IDs.
"""

import hmac
import math
import re
import time


def verify_webhook(body, headers, secret, *, tolerance=300, now=None, max_body_bytes=None):
    """Return False for malformed requests. The shared secret must be nonempty bytes."""
    if not isinstance(body, bytes) or not isinstance(secret, bytes) or not secret:
        return False
    if max_body_bytes is not None:
        if type(max_body_bytes) is not int or max_body_bytes < 0:
            raise ValueError("max_body_bytes must be a nonnegative integer or None")
        if len(body) > max_body_bytes:
            return False
    if type(tolerance) not in (float, int) or not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("tolerance must be finite and nonnegative")

    selected = {}
    for key, value in headers.items():
        name = key.lower()
        if name in ("x-timestamp", "x-signature-256"):
            if name in selected or not isinstance(value, str):
                return False
            selected[name] = value

    timestamp = selected.get("x-timestamp", "")
    signature = selected.get("x-signature-256", "")
    if not re.fullmatch(r"[0-9]{1,12}", timestamp):
        return False
    match = re.fullmatch(r"sha256=([0-9a-fA-F]{64})", signature)
    if not match:
        return False

    current = time.time() if now is None else now
    if not math.isfinite(current) or abs(current - int(timestamp)) > tolerance:
        return False

    mac = hmac.new(secret, timestamp.encode("ascii") + b".", "sha256")
    mac.update(body)
    return hmac.compare_digest(mac.digest(), bytes.fromhex(match[1]))
