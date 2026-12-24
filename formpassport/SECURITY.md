# Security notes

- The scanner accepts HTTP(S) URLs on standard ports only and rejects destinations resolving to non-public IP addresses.
- Browser HTTP requests are limited to GET, HEAD and OPTIONS, and each scan has a request cap.
- Service workers are blocked during scans. Forms are never submitted and purchase buttons are never clicked.
- The scanner uses synthetic test values only and does not store scan reports in a database.
- The authorization checkbox is an attestation, not legal verification of ownership. Only scan systems you own or are explicitly authorized to test.
- DNS checks reduce SSRF risk but are not a substitute for a hardened outbound network proxy or infrastructure-level egress controls. Do not expose this prototype as an unrestricted public scanning service.
- A browser-side pass does not prove server-side acceptance or complete international compatibility.
- Do not enter credentials, private URLs, or real customer information.
