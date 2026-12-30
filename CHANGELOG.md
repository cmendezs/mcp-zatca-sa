# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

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
