# TLS and mutual TLS - Week 4 Task 3

## Concepts (own words)
Key pair, CSR, CA signing, root/intermediate/leaf, truststore, SAN, SNI, handshake,
server vs client authentication, termination / re-encryption / passthrough.
(Fill in 2-3 sentences each from your own understanding.)

## Lab A: public certificate (week4-tls-labA-*.txt)
- Protocol TLS 1.3, cipher TLS_AES_256_GCM_SHA384.
- Chain: leaf example.com -> Cloudflare TLS Issuing ECC CA 3 -> SSL.com TLS Transit ECC CA R2
  -> SSL.com TLS ECC Root CA 2022 (server also sent a cross-signed copy of that root).
- Validity 24 Nov 2026 to 22 Feb 2027 (90 days). SAN: example.com, *.example.com.
- Verification: OK means chain and name valid; it does not prove who the organisation is.

## Lab B: local HTTPS (week4-tls-labB.txt)
| Test | Result | Reason |
|---|---|---|
| No CA trust | exit 60, unable to get local issuer certificate | issuer not in truststore |
| --cacert ca.crt, localhost | 200 | chain and SAN match |
| --cacert, 127.0.0.1 | 200 | IP SAN present |
| Name not in SAN | exit 60, no alternative certificate subject name matches | name check is separate |
| -k | 200 | verification disabled; diagnosis only |
| Plain HTTP to TLS port | exit 52 empty reply | no TLS, listener drops it |

## Lab C: mTLS (week4-tls-labC.txt)
| Test | Result | Rejected by |
|---|---|---|
| No client cert | (record) | server |
| Client cert from untrusted CA | (record) | server |
| Valid client cert | 200 | - |
| Valid client, hostname mismatch | exit 60 | client |
| Valid client, server not trusted | exit 60 | client |
Limits: a 200 proves this client holds a key signed by the trusted CA. It does not prove
authorisation, and /health success does not prove inference works.

## Workplace case study (sanitised; all cells UNVERIFIED until checked)
```text
Caller (integration platform) --> NSG --> Application Gateway --> K8s LoadBalancer --> Inference Pod
         hop 1                   hop 2        hop 3                  hop 4              
```
| Hop | Protocol | TLS ends here? | Server identity presented | Client auth | Truststore holder |
|---|---|---|---|---|---|
| Caller to gateway | HTTPS? (unverified) | unverified | gateway listener cert (unverified) | mTLS? (unverified) | gateway, if mTLS |
| NSG | n/a: L3/L4 filter only, no TLS | no | n/a | n/a | n/a |
| Gateway to LoadBalancer/backend | HTTP or HTTPS? (unverified) | unverified | backend cert? (unverified) | unverified | gateway backend settings |
| LoadBalancer to pod | TCP passthrough likely (unverified) | unverified | pod or ingress cert (unverified) | unverified | n/a |
Questions to verify with the platform owners:
1. Where does TLS terminate, and is there re-encryption to the backend?
2. Is client authentication required at the gateway, and which CA does it trust?
3. If the gateway terminates, how does the pod learn the caller identity (header? none)?
4. Which truststore holds the CA for the gateway's backend connection?
5. What does a "healthy" probe check: TCP, HTTP, or an actual inference call?
Rule: a successful health request does not prove mTLS enforcement or inference success.

## Security hygiene
Keys and certificates from labs live outside the repo (~/tls-lab). .gitignore blocks *.key, *.pem, certs/.
No organisational certificates, internal hostnames or network details are committed.
