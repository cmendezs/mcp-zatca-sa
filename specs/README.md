# mcp-zatca-sa: specification assets

Normative source material for Saudi e-invoicing, as published by the Zakat, Tax and
Customs Authority (ZATCA). All files were supplied by the maintainer.

## Directory layout

- `standards/`: XML and security implementation standards, data dictionary
- `resolutions/`: implementation resolution (unofficial English translation)
- `regulations/`: VAT Implementing Regulations (unofficial English translation)
- `api/`: integration sandbox API descriptions (release 2.1.0), PDF renderings of the OpenAPI
- `guidance/`: technical guideline, developer portal manual, QR note
- `sdk/`: ZATCA SDK archives, kept locally and not committed (they ship a sample private key)

## Sources and versions

The authority URL is the publisher's site. It was not fetched to build this table.

| Standard | Version | Status | Authority URL | Retrieved |
|---|---|---|---|---|
| XML Implementation Standard | 1.2, 2023-05-19 | baseline | https://zatca.gov.sa | 2026-12-30 |
| Security Features Implementation Standards | 1.2, 2023-05-19 | baseline | https://zatca.gov.sa | 2026-12-30 |
| Data Dictionary | 1.2, 2023-05-19 | baseline | https://zatca.gov.sa | 2026-12-30 |
| Implementation Resolution (English) | undated | current | https://zatca.gov.sa | 2026-12-30 |
| Electronic Invoice Resolution (English) | 2021-06-02 | superseded | https://zatca.gov.sa | 2026-12-30 |
| Detailed Technical Guideline | undated | guidance | https://zatca.gov.sa | 2026-12-30 |
| Developer Portal Manual | 3, November 2022 | for onboarding, later | https://zatca.gov.sa | 2026-12-30 |
| QRCodeCreation | undated | historical | https://zatca.gov.sa | 2026-12-30 |
| VAT Implementing Regulations (English) | amended to 2021-10-03 | current as supplied | https://zatca.gov.sa | 2026-12-30 |
| Sandbox APIs: compliance CSID, compliance invoice, production CSID, reporting, clearance | sandbox 2.1.0 | for onboarding and submission, later | https://zatca.gov.sa | 2026-12-30 |
| SDK Java 238 R3.4.9 (KSA Schematron keeps the 20210819 file name) | 3.4.9 | rule reference | https://zatca.gov.sa | 2026-12-30 |

## Where the documents disagree

This package follows the SDK 3.4.9 signed samples. ZATCA's compliance checks have not been run
against it.

| Question | Disagreement | Implemented |
|---|---|---|
| Curve | Security standard: P-256. Guideline and SDK sample: secp256k1 | secp256k1 |
| Signed bytes | Guideline signs the invoice hash; XMLDSig signs `SignedInfo` | the invoice hash |
| Certificate property | Standard: `SigningCertificateV2` and full chain. Guideline: `SigningCertificate` | `SigningCertificate`, one certificate |
| QR tags 6 and 7 | Standard: 32 hash bytes. Guideline sample: Base64 text | Base64 text |
| Digest encoding | Raw bytes or hex string before Base64 | invoice: raw bytes; signed properties and certificate: hex |
| Credit note root | XML standard table says credit note message, its text says `Invoice` | `Invoice` |
| QR tag 9 | CA signature of the certificate, or of the public key | of the certificate |
| QR tag 4 | Security standard: "Invoice total (with VAT)". SDK QR check and signed samples: the amount due (BT-115) where the two differ | the amount due |
| QR length | Security standard: 700 characters. SDK rule: 1000 | 1000 |

## Supplied but not kept

| Document | Reason |
|---|---|
| Security Features Implementation Standards 1.1 (2022-06-24) | replaced by 1.2 |
| XML Implementation Standard, file dated 20220624 | change-tracked view; the 1.2 final text is held |
| Data Dictionary (2022-06) | older than the 2023-05-19 edition held |
| SDK 238 R4.0.0 (2024-10) | R3.4.9 has the later build (2026-11) and ten more rules |
| SDK 2.0.3 | replaced by 3.4.9 |

## Pending specs

| Document | Status | Notes |
|---|---|---|
| VAT Law | `[NEED:]` | the Implementing Regulations speak of the basic rate without giving the percentage |
| Machine-readable OpenAPI files | `[NEED:]` | only PDF renderings are held |
| UBL 2.1 XSD redistribution terms | `[NEED:]` | before bundling the schemas |

## Rules in the SDK beyond the 1.2 standard

The R3.4.9 Schematron has rule IDs that the 2023-05-19 standard does not list, for example
`BR-KSA-97` to `BR-KSA-99` and `BR-KSA-F-07` to `BR-KSA-F-13`.
