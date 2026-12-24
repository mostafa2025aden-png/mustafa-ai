# Security notes

- Only public HTTP(S) destinations are accepted; localhost, private, loopback, link-local and reserved IPs are rejected.
- Browser requests are restricted to GET, HEAD and OPTIONS; form submissions and other mutations are aborted.
- Do not enter credentials or real customer information.
- The authorization checkbox is an attestation, not legal verification of ownership.
- The scanner is an early prototype. Do not use it against systems without explicit permission.
