# webhook-relay
Reliable webhook ingestion, signature verification, and retry delivery service.

## Request size

Call `verify_webhook(body, headers, secret, max_body_bytes=1048576)` before
parsing JSON to accept at most 1 MiB of raw bytes. Larger bodies return
`False` before hashing. The default `None` preserves unlimited verification.
Set a matching limit on the HTTP server to bound memory while reading the body.
