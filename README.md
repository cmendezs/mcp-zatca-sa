# mcp-zatca-sa 🇸🇦

[English](README.md) | [العربية](README.ar.md)

<!-- mcp-name: io.github.cmendezs/mcp-zatca-sa -->

[![PyPI version](https://badge.fury.io/py/mcp-zatca-sa.svg)](https://badge.fury.io/py/mcp-zatca-sa)
[![Python](https://img.shields.io/pypi/pyversions/mcp-zatca-sa.svg)](https://pypi.org/project/mcp-zatca-sa/)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)

## Introduction

A Python MCP server for Saudi e-invoicing (**ZATCA FATOORA**, UBL 2.1, a KSA profile of
EN 16931), built on [**mcp-einvoicing-core**](https://github.com/cmendezs/mcp-einvoicing-core),
the shared base library for e-invoicing MCP servers.

**Scope of 0.1.x:** it builds, validates, hashes, stamps and QR encodes invoices offline. It
does not onboard, clear or report anything with ZATCA. The stamp is experimental: it has not
been verified against ZATCA's compliance checks.

## Installation

### Requirements

- Python ≥ 3.11
- [`mcp-einvoicing-core`](https://github.com/cmendezs/mcp-einvoicing-core) (installed
  automatically as a dependency)

### Using `uvx` (recommended)

```bash
uvx mcp-zatca-sa
```

### Using `uv`

```bash
uv add mcp-zatca-sa
```

### From source

```bash
git clone https://github.com/cmendezs/mcp-zatca-sa.git
cd mcp-zatca-sa
uv sync --all-extras
```

## Configuration

All variables are optional. See `.env.example`.

| Variable | Used by | Meaning |
|---|---|---|
| `ZATCA_SDK_PATH` | validation | Folder holding your copy of the ZATCA SDK, for the UBL schema and official Schematron stages |
| `ZATCA_PRIVATE_KEY_PATH` | `sa__stamp_invoice` | PEM file of the secp256k1 private key |
| `ZATCA_CERTIFICATE_PATH` | `sa__stamp_invoice` | PEM file of the certificate (CSID) |
| `ZATCA_PRIVATE_KEY_PASSWORD` | `sa__stamp_invoice` | Password of the key, when encrypted |

The ZATCA SDK is not shipped with this package. Download it from ZATCA and point
`ZATCA_SDK_PATH` at the extracted folder. Without it, the stages that need it are reported as
`unavailable` and no invoice is reported valid: the best status is `not_verified`.

Use SDK 3.4.9. A ZATCA Schematron that lacks any of its rule IDs is marked `stale`: its findings
are listed, but they do not make an invoice fail, and the result is `not_verified`.

## Claude Desktop integration

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "zatca-sa": {
      "command": "uvx",
      "args": [
        "mcp-zatca-sa"
      ]
    }
  }
}
```

## Cursor integration

Add the same block to either file, then reload Cursor:

- Global: `~/.cursor/mcp.json`
- Project: `.cursor/mcp.json`

```json
{
  "mcpServers": {
    "zatca-sa": {
      "command": "uvx",
      "args": [
        "mcp-zatca-sa"
      ]
    }
  }
}
```

## Kiro integration

Add to either file. Kiro reloads MCP configuration on save.

- Global: `~/.kiro/settings/mcp.json`
- Workspace: `.kiro/settings/mcp.json`

```json
{
  "mcpServers": {
    "zatca-sa": {
      "command": "uvx",
      "args": [
        "mcp-zatca-sa"
      ],
      "disabled": false,
      "autoApprove": []
    }
  }
}
```

Security tip: the key variables hold file paths. Keep the PEM files outside any repository
and readable by your user only.

## Available tools

| Tool | What it does |
|---|---|
| `sa__build_invoice` | Unsigned UBL 2.1 XML for a tax or simplified invoice, credit or debit note |
| `sa__validate_invoice` | Staged validation report |
| `sa__parse_invoice` | XML back to fields |
| `sa__compute_invoice_hash` | Invoice hash, the next document's previous invoice hash |
| `sa__verify_invoice_chain` | Hash chain and invoice counter check |
| `sa__generate_qr` | QR payload and PNG |
| `sa__decode_qr` | QR payload to tags |
| `sa__stamp_invoice` | Cryptographic stamp and QR code (experimental) |
| `sa__get_scope` | What the server covers and what it leaves out |

Parameters are listed in [`docs/TOOLS.md`](docs/TOOLS.md).

### Typical flow

1. `sa__build_invoice` with your invoice fields. VAT rates are your input. For the first
   document of a chain, take `initial_previous_invoice_hash` from `sa__get_scope`.
2. Simplified invoice: `sa__stamp_invoice`, then report it to ZATCA with your own tooling.
   Standard invoice: submit it for clearance; ZATCA applies the stamp and QR code.
3. Keep the returned `invoice_hash` as the next document's previous invoice hash.

### Invoice counter and hash chain

Your system owns the counter and the chain; this server stores neither.

- Never reuse an `invoice_counter_value` and never reset the counter. It goes up for every
  document: invoices, credit notes and debit notes, standard and simplified.
- Chain rejected documents too. A document that ZATCA rejects keeps its counter value, and the
  next document takes a new value and the hash of the rejected one.

### Input checks

`sa__build_invoice` refuses the input, naming the field or the rule, when:

- a field name is unknown, for example `line_charges` (a line charge goes in `line_allowances`
  with `is_charge` set to `true`);
- an amount or a VAT rate has more than two decimals. Unit prices and quantities may have more;
- totals that you give do not add up (`BR-CO-10` to `BR-CO-17`, the category totals and
  `BR-KSA-80`). Leave them out to have them computed;
- a value cannot be written to the XML: `payment_means.creditor_id`, a
  `vat_accounting_currency_code` other than `SAR`, a second VAT total that differs from the one
  written, an identifier scheme without its identifier, a preceding invoice date without its
  reference, a VAT rate on category `O` allowances, an unused exemption, or an issue time with
  fractions of a second or a time zone other than UTC.

The seller and the buyer each have one other identification: `other_id`, or one entry of
`identifiers`. A second one is refused (`BR-KSA-08` for the seller).

Every other accepted field is written to the XML. ZATCA's data dictionary does not list some of
them, such as the due date, buyer reference, contacts and item description: they are written as
additional UBL 2.1 elements, which the XML standard allows.

### Validation stages

| Stage | Source | Blocks | Needs the SDK |
|---|---|---|---|
| `xsd` | UBL 2.1 schema | yes | yes |
| `en16931` | ZATCA's EN 16931 Schematron | yes | yes |
| `en16931_rules` | Mandatory field, total and VAT category rules written in this package | yes | no |
| `ksa_rules` | KSA business rules written in this package | yes | no |
| `zatca_schematron` | ZATCA's KSA Schematron | yes | yes |
| `integrity` | Hash, stamp, QR, previous invoice hash | yes | no |

A stage that blocks makes the invoice `invalid` on a finding of severity `error`. Warnings are
listed and do not block.

The report has one `status`:

| `status` | Meaning | `valid` |
|---|---|---|
| `valid` | No error, and `xsd`, `en16931` and `zatca_schematron` ran and passed | `true` |
| `invalid` | A stage failed | `false` |
| `not_verified` | No error found, but one of those three stages did not run | `false` |

`en16931_rules` and `ksa_rules` cover part of ZATCA's rules. The others, mostly field length
limits, decimal places and code lists, run only in `en16931` and `zatca_schematron`.

The QR code of an invoice must hold the seller name, VAT number, time, total and VAT of that
invoice (tags 1 to 5). Tag 4 is the amount due, as ZATCA's SDK checks it.

## Architecture

`ZatcaInvoice` subclasses `EN16931Invoice` from `mcp_einvoicing_core.en16931`, because the
ZATCA XML Implementation Standard is based on EN 16931. An EN 16931 pass alone is not KSA
compliance.

## Vendor neutrality

This server implements the standard itself: documents are built and validated locally, and your
signing keys stay in your infrastructure. It is not a client for a commercial invoicing
platform. In the ZATCA model you exchange documents with the authority's own platform; this
package does not do that yet.

## Supported standards

- Electronic Invoice XML Implementation Standard 1.2 (2023-05-19)
- Security Features Implementation Standards 1.2 (2023-05-19)
- Rule identifiers and severities follow the ZATCA SDK 3.4.9

Sources and open questions are listed in [`specs/README.md`](specs/README.md).

## Tests

```bash
uv run pytest
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Other e-invoicing MCP servers

| Country | Server |
|---------|--------|
| 🌍 Global | [mcp-einvoicing-core](https://github.com/cmendezs/mcp-einvoicing-core) |
| 🇧🇪 Belgium | [mcp-einvoicing-be](https://github.com/cmendezs/mcp-einvoicing-be) |
| 🇧🇷 Brazil | [mcp-nfe-br](https://github.com/cmendezs/mcp-nfe-br) |
| 🇭🇷 Croatia | [mcp-eracun-hr](https://github.com/cmendezs/mcp-eracun-hr) |
| 🇫🇷 France | [mcp-facture-electronique-fr](https://github.com/cmendezs/mcp-facture-electronique-fr) |
| 🇩🇪 Germany | [mcp-einvoicing-de](https://github.com/cmendezs/mcp-einvoicing-de) |
| 🇬🇷 Greece | [mcp-mydata-gr](https://github.com/cmendezs/mcp-mydata-gr) |
| 🇮🇳 India | [mcp-einvoicing-in](https://github.com/cmendezs/mcp-einvoicing-in) |
| 🇮🇹 Italy | [mcp-fattura-elettronica-it](https://github.com/cmendezs/mcp-fattura-elettronica-it) |
| 🇲🇽 Mexico | [mcp-cfdi-mx](https://github.com/cmendezs/mcp-cfdi-mx) |
| 🇴🇲 Oman | [mcp-fawtara-om](https://github.com/cmendezs/mcp-fawtara-om) |
| 🇵🇱 Poland | [mcp-ksef-pl](https://github.com/cmendezs/mcp-ksef-pl) |
| 🇷🇴 Romania | [mcp-efactura-ro](https://github.com/cmendezs/mcp-efactura-ro) |
| 🇸🇦 Saudi Arabia | [mcp-zatca-sa](https://github.com/cmendezs/mcp-zatca-sa) |
| 🇸🇬 Singapore | [mcp-invoicenow-sg](https://github.com/cmendezs/mcp-invoicenow-sg) |
| 🇸🇰 Slovakia | [mcp-elektronicka-faktura-sk](https://github.com/cmendezs/mcp-elektronicka-faktura-sk) |
| 🇪🇸 Spain | [mcp-facturacion-electronica-es](https://github.com/cmendezs/mcp-facturacion-electronica-es) |
| 🇦🇪 United Arab Emirates | [mcp-einvoicing-ae](https://github.com/cmendezs/mcp-einvoicing-ae) |

## License

This project is licensed under the **Apache 2.0** license: see [LICENSE](LICENSE) for details.
For the full version history, see [CHANGELOG.md](CHANGELOG.md).
