import { defineConfig } from "astro/config";
import starlight from "@astrojs/starlight";
import starlightLlmsTxt from "starlight-llms-txt";

export default defineConfig({
  site: "https://cmendezs.github.io",
  base: "/mcp-zatca-sa/",
  integrations: [
    starlight({
      title: "mcp-zatca-sa",
      description: "Saudi Arabia e-invoicing (ZATCA FATOORA, UBL 2.1): offline MCP server, early scaffold",
      customCss: ["./src/styles/docs-theme.css"],
      social: [
        { icon: "github", label: "GitHub", href: "https://github.com/cmendezs/mcp-zatca-sa" },
      ],
      sidebar: [
        { label: "Overview", link: "/" },
        { label: "Tools", link: "/tools/" },
        { label: "Changelog", link: "/changelog/" },
        { label: "Contributing", link: "/contributing/" },
        { label: "Security", link: "/security/" },
        { label: "Code of Conduct", link: "/code-of-conduct/" },
      ],
      plugins: [
        starlightLlmsTxt({
          projectName: "mcp-zatca-sa",
          description: "Saudi Arabia e-invoicing (ZATCA FATOORA, UBL 2.1): offline MCP server, early scaffold",
          customSets: [
            {
              label: "Key links",
              description: "PyPI and MCP registry entries",
              links: ["https://pypi.org/project/mcp-zatca-sa/", "https://registry.modelcontextprotocol.io/v0/servers?search=io.github.cmendezs/mcp-zatca-sa"],
            },
          ],
        }),
      ],
    }),
  ],
});
