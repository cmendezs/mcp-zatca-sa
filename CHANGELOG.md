# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

## [0.1.1] - 2026-12-31

### Fixed

- `sa__build_invoice` refuses amounts and VAT rates with more than two decimals instead of
  rounding them without notice. The serializer refuses them too.
- `sa__build_invoice` refuses unknown or misspelled field names, which were ignored before.
- Accepted fields that never reached the XML are now written: due date, buyer and project
  references, billing period, preceding invoice date, item description and identifiers, line
  accounting reference, seller and buyer contact and electronic address, payment account name,
  BIC, payment ID and mandate, and the profile. A value with no place in the XML is refused by
  name.
- Payment terms are written to `PayeeFinancialAccount/PaymentNote`, the path the ZATCA data
  dictionary gives (KSA-22), and no longer to `PaymentTerms`.
- A UTC issue time keeps its `Z`, when built and when parsed.
- An outdated ZATCA Schematron in `ZATCA_SDK_PATH` is marked `stale` and no longer fails a
  document.

### Changed

- Requires `mcp-einvoicing-core` 1.42.4 or later.
- The documentation states the invoice counter and hash chain rules a caller must follow.

## [0.1.0] - 2026-12-31

First release.

### Added

- Build and parse UBL 2.1 tax and simplified invoices, credit and debit notes, prepayments.
- Staged validation: KSA business rules, EN 16931 (informational), integrity, and the UBL
  schema and ZATCA Schematron when a local ZATCA SDK is configured.
- Invoice hash and hash chain, QR code, XAdES cryptographic stamp (experimental).
- Nine `sa__` tools.

### Known limitations

- No onboarding, clearance or reporting calls to ZATCA.
- The cryptographic stamp has not been verified against ZATCA's compliance checks.
- The package's own rules cover part of the KSA rules; the rest need a local ZATCA SDK.
