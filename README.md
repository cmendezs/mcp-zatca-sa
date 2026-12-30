# mcp-zatca-sa 🇸🇦

<!-- mcp-name: io.github.cmendezs/mcp-zatca-sa -->

![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)

## Introduction

A Python MCP server for Saudi e-invoicing (**ZATCA FATOORA**, UBL 2.1, a KSA profile of
EN 16931), built on [**mcp-einvoicing-core**](https://github.com/cmendezs/mcp-einvoicing-core),
the shared base library for e-invoicing MCP servers.

**Status: early scaffold, not released.** It cannot build, validate, sign or submit invoices
yet. The only tool reports the scope.

## Installation

The package is not on PyPI yet. Install it from a clone:

```bash
git clone https://github.com/cmendezs/mcp-zatca-sa.git
cd mcp-zatca-sa
uv sync --all-extras
```

After the first release:

```bash
uvx mcp-zatca-sa
```

## Configuration

No environment variables are required.

## Claude Desktop integration

Add to `claude_desktop_config.json` once the package is released:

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

Security tip: if a later version needs secrets, keep them out of this file with
`"VAR_NAME": "${VAR_NAME}"` interpolation.

## Available tools

- `sa__get_scope`: what the server covers and what it leaves out

## Architecture

`ZatcaInvoice` subclasses `EN16931Invoice` from `mcp_einvoicing_core.en16931`, because the
ZATCA XML Implementation Standard is based on EN 16931. KSA business rules are not
implemented yet, and an EN 16931 pass alone is not KSA compliance.

## Vendor neutrality

This server is meant to implement the standard itself: documents are built and validated
locally, and your signing keys stay in your infrastructure. It is not a client for a
commercial invoicing platform. In the ZATCA model you exchange documents with the authority's
own platform; this package does not do that yet.

## Supported standards

Target baseline, not yet implemented:

- Electronic Invoice XML Implementation Standard 1.2 (2023-05-19)
- Security Features Implementation Standards 1.2 (2023-05-19)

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
| 🇫🇷 France | [mcp-facture-electronique-fr](https://github.com/cmendezs/mcp-facture-electronique-fr) |
| 🇩🇪 Germany | [mcp-einvoicing-de](https://github.com/cmendezs/mcp-einvoicing-de) |
| 🇬🇷 Greece | [mcp-mydata-gr](https://github.com/cmendezs/mcp-mydata-gr) |
| 🇮🇳 India | [mcp-einvoicing-in](https://github.com/cmendezs/mcp-einvoicing-in) |
| 🇮🇹 Italy | [mcp-fattura-elettronica-it](https://github.com/cmendezs/mcp-fattura-elettronica-it) |
| 🇲🇽 Mexico | [mcp-cfdi-mx](https://github.com/cmendezs/mcp-cfdi-mx) |
| 🇵🇱 Poland | [mcp-ksef-pl](https://github.com/cmendezs/mcp-ksef-pl) |
| 🇸🇦 Saudi Arabia | [mcp-zatca-sa](https://github.com/cmendezs/mcp-zatca-sa) |
| 🇸🇬 Singapore | [mcp-invoicenow-sg](https://github.com/cmendezs/mcp-invoicenow-sg) |
| 🇪🇸 Spain | [mcp-facturacion-electronica-es](https://github.com/cmendezs/mcp-facturacion-electronica-es) |
| 🇦🇪 United Arab Emirates | [mcp-einvoicing-ae](https://github.com/cmendezs/mcp-einvoicing-ae) |

## License

This project is licensed under the **Apache 2.0** license: see [LICENSE](LICENSE) for details.
For the full version history, see [CHANGELOG.md](CHANGELOG.md).
