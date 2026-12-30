# mcp-zatca-sa: specification assets

Normative source material for Saudi e-invoicing, as published by the Zakat, Tax and
Customs Authority (ZATCA). All files were supplied by the maintainer.

## Directory layout

- `standards/`: XML and security implementation standards, data dictionary
- `resolutions/`: implementation resolution (unofficial English translation)
- `guidance/`: technical guideline, developer portal manual, QR note
- `sdk/`: ZATCA SDK archive, kept locally and not committed (it ships a sample private key)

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
| Developer Portal Manual | undated | for onboarding, later | https://zatca.gov.sa | 2026-12-30 |
| QRCodeCreation | undated | historical | https://zatca.gov.sa | 2026-12-30 |
| SDK 2.0.3 (Schematron 2021-08-19) | 2.0.3 | superseded | https://zatca.gov.sa | 2026-12-30 |

## Open questions between the documents

| Question | Disagreement |
|---|---|
| Curve | Security standard: P-256. Guideline and SDK sample: secp256k1 |
| Signed bytes | Guideline signs the invoice hash; XMLDSig signs `SignedInfo` |
| Certificate property | Standard: `SigningCertificateV2` and full chain. Guideline: `SigningCertificate` |
| QR tags 6 and 7 | Standard: 32 hash bytes. Guideline sample: Base64 text |
| Digest encoding | Base64 of raw bytes or of the hex string, depending on the digest |
| Credit note root | XML standard table says credit note message, its text says `Invoice` |
| QR tag 9 | CA signature of the certificate, or of the public key |

## Pending specs

| Document | Status | Notes |
|---|---|---|
| Current ZATCA SDK | `[NEED:]` | official KSA Schematron matching the 2023 standard |
| VAT Law or Implementing Regulations | `[NEED:]` | citation for the VAT rate |
| OpenAPI files and sandbox samples | `[NEED:]` | onboarding, clearance, reporting |
| UBL 2.1 XSD redistribution terms | `[NEED:]` | before bundling the schemas |
