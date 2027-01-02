# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

## [0.1.3] - 2027-01-02

### Breaking

- `valid` is `true` only when the UBL schema and both ZATCA stylesheets ran and passed. The
  report has a new `status`: `valid`, `invalid` or `not_verified`. Without `ZATCA_SDK_PATH`, or
  with an outdated ZATCA Schematron, a document without errors is now `not_verified` with
  `valid: false`.
- `compliant_with_implemented_ksa_rules` follows `valid`.
- Errors of ZATCA's EN 16931 stylesheet make a document invalid.
- `sa__build_invoice` refuses totals given by the caller that do not add up.
- The stage `en16931` is `unavailable` without the SDK. Core's generic EN 16931 rules, which do
  not fit the KSA profile and failed every correct invoice, are no longer used.
- A QR code whose tags 1 to 5 are missing or differ from the invoice makes it invalid.

### Fixed

- A prepayment line is written with the quantity `0.00`. With `0`, every invoice deducting a
  prepayment broke ZATCA rule `BR-22`.
- QR tag 4 holds the amount due (BT-115), not the total with VAT, as the QR check of the ZATCA
  SDK 3.4.9 requires. This changes the QR code of invoices with a prepayment or a rounding
  amount. QR codes of such invoices made with an earlier version do not pass that check.

### Added

- Stage `en16931_rules`: mandatory field, total and VAT category rules that run without the SDK.

### Changed

- Requires `mcp-einvoicing-core` 1.46.1 or later. It refuses XML with a DOCTYPE declaration.

## [0.1.2] - 2026-12-31

### Fixed

- The legal registration identifier of the seller and buyer (BT-30, BT-47) and its scheme are
  written to `PartyLegalEntity/CompanyID` and parsed back. With `mcp-einvoicing-core` 1.44.0
  they were accepted and left out of the XML. ZATCA's data dictionary does not list them; they
  do not replace `other_id`, which `BR-KSA-08` and `BR-KSA-14` check.
- The `identifiers` list of the seller and buyer (BT-29, BT-46) is written to
  `PartyIdentification` and parsed back. It counts together with `other_id`, and an identifier
  given in both is written once. A party has one other identification: a second one is
  refused (`BR-KSA-08` for the seller, BT-46 for the buyer). ZATCA's data dictionary lists the
  buyer's as `0..*`, but the SDK 3.4.9 Schematron stops with a runtime error on two.

### Changed

- Requires `mcp-einvoicing-core` 1.44.1 or later.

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
