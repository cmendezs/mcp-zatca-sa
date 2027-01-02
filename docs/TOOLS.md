# Tool reference — `mcp_zatca_sa`

This file is generated from the MCP server's tool registry by `scripts/gen_tool_reference.py`. Do not edit it by hand; run the script instead.

**Tools:** 9

## `sa__build_invoice`

Build the unsigned UBL 2.1 XML of a tax or simplified invoice, credit or debit note.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `invoice` | object | yes |  | Fields of ZatcaInvoice. Required: invoice_number, invoice_date, issue_time, transaction_code (0100000 standard, 0200000 simplified), invoice_counter_value, previous_invoice_hash, seller, line_items. invoice_type_code is 388 (invoice), 381 (credit) or 383 (debit). VAT rates are caller input, per line (tax_rate) and per document allowance or charge. Exemption codes go in ``exemptions``, for example {"Z": {"code": "VATEX-SA-32", "reason": "Export of goods"}}. Totals left out are computed. Totals that are given must add up (EN 16931 rules BR-CO-10 to BR-CO-17), or the invoice is refused. document_uuid is generated when absent. For the first document of a chain, previous_invoice_hash is the value returned by sa__get_scope as initial_previous_invoice_hash. Never reuse an invoice_counter_value. A rejected document keeps its counter value, and the next document chains to its hash. Unknown field names are refused, as are amounts and VAT rates with more than two decimals (unit prices and quantities may have more). A line charge goes in line_allowances with is_charge true. Every accepted field is written to the XML, or refused by name: payment_means.creditor_id, for one, has no place in a ZATCA invoice. |

## `sa__compute_invoice_hash`

Compute the invoice hash, the previous invoice hash of the next document.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `xml` | string | yes |  |  |

## `sa__decode_qr`

Decode a QR payload. Tags 1 to 7 are text, tags 8 and 9 are returned as hex.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `payload` | string | yes |  |  |

## `sa__generate_qr`

Return the QR payload and its PNG image.

A stamped invoice returns the QR it carries. An unsigned standard invoice
returns tags 1 to 6. A simplified invoice needs sa__stamp_invoice first.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `xml` | string | yes |  |  |

## `sa__get_scope`

Report what this server supports today and what it leaves out.

_No parameters._

## `sa__parse_invoice`

Read a ZATCA invoice XML into its fields.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `xml` | string | yes |  |  |

## `sa__stamp_invoice`

Add the cryptographic stamp and QR code to an unsigned invoice. Experimental.

The key and certificate are read from the PEM files named by
ZATCA_PRIVATE_KEY_PATH and ZATCA_CERTIFICATE_PATH (optional
ZATCA_PRIVATE_KEY_PASSWORD). They are never taken as tool input or returned.
Standard invoices are stamped by ZATCA at clearance, so stamping is needed for
simplified invoices.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `xml` | string | yes |  |  |

## `sa__validate_invoice`

Validate a ZATCA invoice XML, stage by stage.

The stages xsd, en16931 and zatca_schematron need a local copy of the ZATCA SDK
(environment variable ZATCA_SDK_PATH) and are reported as unavailable without
it. en16931_rules, ksa_rules and integrity always run, and cover a part of the
ZATCA rules only.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `xml` | string | yes |  | The invoice XML. |
| `previous_invoice_hash` | string | null | no | `None` | Hash of the preceding document, to check the chain link. |

## `sa__verify_invoice_chain`

Check the hash chain and counter of invoices given in issuing order.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `invoices` | array[string] | yes |  | Invoice XML documents, oldest first. |
| `first_previous_invoice_hash` | string | null | no | `None` | Expected previous hash of the first document. |
