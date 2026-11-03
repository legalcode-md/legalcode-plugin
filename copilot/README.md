# Legalcode for Microsoft 365 Copilot Chat and Cowork

Research primary legal sources through the hosted Legalcode MCP connection. The included
`legalcode-mcp-guide` helps Cowork discover coverage, find authorities, verify source text,
and present citations with official links. Copilot Chat gets a declarative agent with the
same research workflow adapted to Microsoft's instruction limit. Both use the hosted MCP
server's current tool schemas: Discover, Search, Fetch, Patent Search, Patent Fetch, Analyze,
and Trace. Coverage and access vary by source, jurisdiction, and account.

## Install and connect

Build the ZIP using the [repository build instructions](https://github.com/legalcode-md/legalcode-plugin/blob/main/docs/copilot-submission.md).
Use a Microsoft 365 work account with access to the intended Copilot surface and permission
to install custom apps. Register Microsoft authentication before creating the upload ZIP;
the build refuses to package an unresolved OAuth registration.
For personal testing, install Microsoft 365 Agents Toolkit and run:

```sh
npm install -g @microsoft/m365agentstoolkit-cli
atk auth login
atk install --file-path ./dist/legalcode-copilot-1.1.1.zip --scope Personal
```

For tenant distribution, an administrator uploads the ZIP through Microsoft 365 admin center >
Manage apps > Upload custom app > Add agent. In Copilot Chat, open **Legalcode** from the Agents
sidebar and complete Legalcode sign-in when prompted. In Cowork, open Sources & Skills > Plugins,
enable Legalcode, and sign in when prompted. These hosts can maintain separate connections.
Tenant policy, licensing and feature availability affect installation and use. Public App Store
distribution requires a separate Partner Center submission.

The app manifest (1.29) bundles the Chat agent and Cowork plugin. Both connect to
`https://mcp.legalcode.md/mcp`. Cowork uses URL-only Dynamic Client Registration (DCR).
Chat uses the `RemoteMCPServer` action in `ai-plugin.json`, an `OAuthPluginVault` reference
to a separately registered Microsoft OAuth configuration with PKCE, and dynamic tool discovery.
Omitted Cowork authorization does not mean anonymous access. Credentials and unresolved
registration placeholders must never appear in an upload ZIP.

The package configures both hosts; local validation alone does not prove successful sign-in
or research in either host. Run both sets of reviewer scenarios before submission. See
[Microsoft's Chat MCP guide](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/build-mcp-plugins)
and [Cowork packaging guide](https://learn.microsoft.com/en-us/copilot/cowork/cowork-plugin-development).

## Try it

- “What Icelandic legislation and court decisions address termination of employment? Verify the relevant passages and link the official sources.”
- “Find this EU directive and trace its Icelandic implementation. Distinguish indexed relationships from verified source text.”
- “Retrieve patent publication EP1000000A1. Say whether claims and description text were actually retrieved.”

The guide checks current source coverage before research. Missing coverage, unavailable tools,
access restrictions, and incomplete text must be stated explicitly.

## Optional skills

The package includes one research guide. Browse the separate
[Legalcode skill collection](https://github.com/legalcode-md/skills),
[task and practice-area catalogue](https://github.com/legalcode-md/skills/blob/main/CATALOG.md),
[jurisdiction workflows](https://github.com/legalcode-md/skills/tree/main/skills/jurisdictions), and
[general workflows](https://github.com/legalcode-md/skills/tree/main/skills/general).

[Document-to-skill](https://github.com/legalcode-md/skills/tree/main/skills/general/drafting-documents/legalcode-document-to-skill)
and [Tabulate](https://github.com/legalcode-md/skills/tree/main/skills/general/drafting-documents/legalcode-tabulate)
are optional workflows. A link does not install a skill. Check its host support, prerequisites,
and license before installing it separately.

## Data handling and license

Selected tool arguments, including search terms, jurisdictions, filters, source identifiers, and
requested text ranges, are sent to the hosted Legalcode service. Legalcode returns legal-source
metadata and text. Patent tools access the external European Patent Office service through
Legalcode. Include confidential matter details in queries only when necessary and authorized.

The package requests no Microsoft Graph permissions and includes no document-upload workflow,
executable helpers, or hooks. Account and operational records are handled under the
[privacy policy](https://legalcode.md/privacy); this package does not promise zero retention.

Published as **Legalcode**, operated by **Fordæmi ehf.** See [terms](https://legalcode.md/terms) and
[support](https://legalcode.md/contact). The package and guide use the [MIT license](../LICENSE).
Optional skills retain their own licenses. Verify legal conclusions against the underlying sources.
