# The TLS 1.3 handshake

TLS 1.3 completes its handshake in one round trip. The client sends a ClientHello that already contains its key share for an elliptic-curve Diffie-Hellman exchange. The server answers with its own key share, its certificate and a signature proving it holds the private key. After this single round trip both sides derive the session keys and encrypted application data can flow.

## What changed from TLS 1.2

Static RSA key exchange was removed, so every session uses an ephemeral key and benefits from forward secrecy: stealing the server's long-term key later does not reveal past traffic. Weak algorithms such as RC4, SHA-1 signatures and CBC cipher suites were also dropped.

## Resumption

A client that has already talked to the server can use a pre-shared key to resume. With 0-RTT early data it can even send a request in its first flight, but this data can be replayed by an attacker, so it should only carry idempotent requests.
