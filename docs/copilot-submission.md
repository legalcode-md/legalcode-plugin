# Microsoft 365 Copilot Chat and Cowork package

Source: [`plugins/legalcode-copilot`](../plugins/legalcode-copilot).
Canonical repository: <https://github.com/legalcode-md/legalcode-plugin>.

One app bundles a Chat declarative agent, its authenticated remote MCP action, a Cowork
connector, and one Cowork MCP research guide. The Cowork guide and examples
are byte-identical to the current Claude guide. Chat receives a reviewed adaptation of that
workflow within Microsoft's 8,000-character instruction limit. The Cowork guide links
to Document-to-skill, Tabulate, and jurisdiction/task skills for separate installation; Chat instructions carry no external links.
Claude and OpenAI keep their own package formats and release versions.

## Build and validate

Local validation, without a Microsoft registration or an upload artifact:

```sh
uv run --python 3.13 --with-requirements requirements-copilot.txt \
  python scripts/build_copilot_package.py --check
```

To create an upload ZIP, first complete the authentication registration below. Pass its
non-secret Microsoft reference ID as `LEGALCODE_MCP_AUTH_ID` or `--auth-config-id`:

```sh
uv run --python 3.13 --with-requirements requirements-copilot.txt \
  python scripts/build_copilot_package.py
```

The build downloads Microsoft's official app 1.29, declarative agent 1.8 and plugin 2.4 schemas
and checks their pinned canonical JSON digests before validation. Network access is required.
If a schema changes, review the
semantic diff before deliberately updating the pinned hash. Python's schema self-check is
skipped because unused Microsoft definitions contain JavaScript Unicode regex syntax;
validation of the actual manifest still runs.

Checks cover all three schemas, both host components, an authenticated Chat runtime,
embedded Chat instructions, one guide/connector, current seven-tool examples,
guide parity with Claude, Agent Skills validation, icon dimensions and outline transparency,
local references, exact file inventory, common secret patterns, ZIP
integrity, and extracted/compiled byte equality. A guide digest requires reviewing the Chat
adaptation whenever the canonical guide changes. No executable helper is included. The
build refuses to produce a release ZIP with an unresolved or local-validation-only OAuth ID.

Outputs:

- `dist/legalcode-copilot-1.1.1.zip`
- `dist/legalcode-copilot-1.1.1.zip.sha256`
- `dist/legalcode-copilot-1.1.1.validation.json`

GitHub Actions validates the source on every relevant change. Configure the repository variable
`LEGALCODE_MCP_AUTH_ID` after registering authentication to enable the upload-artifact build.
The manifest, icons, Chat agent, MCP action and research guide sit directly inside the ZIP; no enclosing folder.
README, LICENSE and the Chat instruction source stay in the repository: Microsoft certification
rejected them as unexpected package files. The build embeds `copilot/chat-instructions.md` into
`declarativeAgent.json`.
Keep the manifest's app ID stable for updates and increment its version for releases.

For Microsoft's additional package checks, install Agents Toolkit and run:

```sh
npm install -g @microsoft/m365agentstoolkit-cli
atk validate --package-file ./dist/legalcode-copilot-1.1.1.zip \
  --validate-method validation-rules --telemetry false
```

These checks do not establish successful tenant installation, OAuth consent, live research in
Chat or Cowork, or Microsoft approval. Follow `copilot/README.md` to install and run the reviewer scenarios.

The initial local build on 2026-10-15 passed the checks above. Agents Toolkit 1.1.18's
`validation-rules` check required Microsoft 365 sign-in before returning a validation result;
that platform check remains pending. Public Legalcode OAuth discovery advertised DCR and PKCE
S256, and the live server card advertised all seven read-only tools on `/mcp`.

## Authentication registration

Manifest 1.29 permits a URL-only `agentConnectors[].toolSource.remoteMcpServer`. The connector
points to `https://mcp.legalcode.md/mcp` and deliberately omits `authorization`. In Cowork this
uses Dynamic Client Registration (DCR), rather than declaring anonymous access or embedding a
dummy vault reference. Legalcode's current issuer is `https://legalcode.md/api/auth`; its
metadata advertises `/api/auth/oauth2/register`, confidential-client authentication and PKCE S256.

Chat is configured through `copilotAgents.declarativeAgents` → `declarativeAgent.json` →
`ai-plugin.json`. Its `RemoteMCPServer` runtime uses dynamic tool discovery and requires an
`OAuthPluginVault` registration reference. A URL-only Cowork connector does not supply that
Chat registration, and the Cowork SKILL.md is not automatically Chat's agent instructions.

The checked-in `copilot/m365agents.yml` registers a static OAuth configuration only; it does not install
or publish the app. It permits any Microsoft 365 tenant (for public distribution), uses
`applicableToApps: AnyApp` as required for MCP callers, and restricts the target to the Legalcode
MCP URL. Keep the stable app ID in the action because the provisioning driver validates it;
with `AnyApp` it does not restrict which app can reference the registration.
It uses authorization-code flow, PKCE and `client_secret_post`. Credentials live only in ignored
environment files and Microsoft's token vault; the upload ZIP contains the public configuration
reference. The issuer's DCR endpoint can issue the confidential client credentials, while
Microsoft stores this as a **static** OAuth configuration. The callback is exactly
`https://teams.microsoft.com/api/platform/v1.0/oAuthRedirect`.

```sh
npm install -g @microsoft/m365agentstoolkit-cli
atk auth login m365
mkdir -p copilot/env
# Create copilot/env/.env.release with TEAMSFX_ENV=release if it does not exist.
# Store LEGALCODE_OAUTH_CLIENT_ID and LEGALCODE_OAUTH_SCOPE in that file.
# Store SECRET_LEGALCODE_OAUTH_CLIENT_SECRET in copilot/env/.env.release.user (mode 0600).
atk provision --folder ./copilot --env release --interactive false --telemetry false
```

Use `partnercenter@robertfordaemi.onmicrosoft.com` in the publishing tenant. Provision writes
`LEGALCODE_MCP_AUTH_ID` to the ignored `copilot/env/.env.release`. Use that reference for the
release build. Never substitute an OAuth client ID, client secret, access token, or invented ID.
Store credentials only in the provider's vault, never in app manifests or Git.

On 2026-10-30, toolkit 1.1.18 recognized the publishing account, but Teams region discovery
returned HTTP 401. Work IQ Dev Tools 0.22.0 signed in successfully; Robert explicitly accepted
its developer-tool EULA. The alternative command is
`wiqd agent provision --path ./copilot --env release`. It requires a generated `copilot/appPackage`
copy of `plugins/legalcode-copilot` for project preflight; that staging directory is ignored.

Legalcode's existing app identity was registered as a private development draft in Developer
Portal, preserving app ID `4d9bbf6d-eefd-474f-b001-5751d7bd8e42`. This identity-only draft is not
an installable release and was not published. DCR registration still returned HTTP 403 with
`ConfigCreateError` / target `Dynamic` after the identity existed. Static OAuth configuration
creation returned the same error with target `Custom`. These errors do not establish a licensing
requirement or a Legalcode runtime failure.

Legalcode's authorization server issued one confidential client at HTTP 201, using the exact
Microsoft callback and `client_secret_post`. Its credentials are held in ignored files with
restricted permissions. The manual Microsoft OAuth form was then prepared with PKCE enabled
and the existing app ID. The initial attempts did not return a successful Microsoft auth
reference. Identifiers embedded in failed API errors are not successful registrations.

Microsoft's OAuth instructions (updated 2026-10-28, checked 2026-10-30) explicitly require
**Any Teams app** for MCP registrations. A registration restricted to an existing Teams app
may provision, but Copilot cannot resolve that app binding and tool calls return HTTP 404.
The previous local `SpecificApp` setting was incorrect and is now corrected to `AnyApp`.
This does not establish the cause of the earlier HTTP 403 configuration-creation failures.
Robert explicitly approved the broader app restriction. On 2026-10-30 the portal visibly
selected **Any Teams app**, and Save was attempted with the manually entered client secret.
The form did not provide a successful registration reference. A separate visit to the OAuth
registration list reported `Error while reading OAuthConfigurationRegistration list for user`;
the apparent empty state must not be interpreted as a successful empty list.

The same publishing account was verified as **Global Administrator** and **Unlicensed** in
Microsoft 365 admin center. Billing > Licenses loaded with zero subscription products. This is
a development/test-environment readiness gap, not proof of the cause of Microsoft's registry
error. A supported Microsoft 365 environment is required for live testing; a paid Copilot add-on
is not universally required for Chat agents with custom actions. See
[Microsoft's environment prerequisites](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/prerequisites).
At that stage no subscription or billing changes had been made. A local support draft is retained
under ignored `dist/`.

### Verified registration and package build, 30 October 2026

A clean browser reproduced the OAuth list HTTP 403 before product provisioning. After a
Microsoft 365 Business Basic + Copilot Business trial was provisioned and its licence assigned
to the publishing account, the registry list returned HTTP 200 and an empty array. The request
route changed from `cosmicprodamer` to `cosmicprodemea`. This establishes the observed sequence;
it does not isolate the minimum licence or provisioning component required by the registry.
The trial's recurring billing was disabled and verified after reload.

The existing Legalcode client was registered successfully through Developer Portal. Creation
returned HTTP 200; separate reads, including after reload, returned HTTP 200 for the saved
record. Readback confirmed `AnyApp`, `AnyTenant`, PKCE, `PostRequestBody`, the public `/mcp`
URL, and the intended Legalcode client ID, endpoints, and scopes. The verified non-secret
configuration reference is retained in ignored `copilot/env/.env.release` as
`LEGALCODE_MCP_AUTH_ID`; the secret remains outside the package and Git.

`dist/legalcode-copilot-1.1.0.zip` was built with that reference. Official schemas, skill-file
types, guide parity, compiled/extracted byte equality, icons, and ZIP integrity passed.
An additional check confirmed the retained client secret is absent from every uncompressed
ZIP entry. Personal sideload through Agents Toolkit 1.1.18 succeeded, and Legalcode opened
in Copilot Chat. The first code exchanges returned HTTP 200, but Microsoft omitted the
resource parameter, so the provider issued opaque tokens that the MCP JWT verifier rejected
with `ERR_JWS_INVALID` / HTTP 401. The saved Microsoft authorization endpoint now includes
`?resource=https%3A%2F%2Fmcp.legalcode.md%2Fmcp`, matching `copilot/m365agents.yml`.
After signing out of this agent connection in Copilot Settings and reauthorizing in a new
chat, server logs confirmed the resource parameter, HTTP 200 code exchange, and successful
JWT-authenticated MCP calls. Copilot Chat returned Icelandic Discover coverage. The vault
reference and 1.1.0 ZIP are unchanged by this configuration fix.

Cowork, Search/Fetch, refresh using the new resource-bound grant, Free-account and cross-tenant
scenarios, and Microsoft store acceptance remain separate verification steps. Sanitized registration
readback and HTTP evidence are retained under ignored
`dist/oauth-fresh-browser-evidence-2026-10-30/`.

The manifest requests no Graph permissions. Tool arguments go to Legalcode; patent tools use
the EPO service through Legalcode. Account/operational retention follows the privacy policy.
See the [package disclosure](../copilot/README.md#data-handling-and-license).

## Reviewer scenarios

1. Install in an eligible Microsoft 365 work tenant; record the returned app/title IDs privately.
2. In Chat, select Legalcode from Agents and sign in. Separately enable the Cowork plugin and
   sign in. Confirm success in each authenticated host; metadata discovery is insufficient.
3. Ask what Icelandic law and case sources are available. Confirm current Discover coverage
   governs tool selection and no unavailable source is promised.
4. Research an Icelandic employment question. Confirm Search candidates are followed by Fetch,
   with readable legal citations, exact provision locators, and official links in the answer.
5. Ask for EU-to-national implementation tracing. Confirm relationship targets are verified
   through Fetch and missing evidence is reported explicitly.
6. Retrieve an exact patent publication. Confirm separate patent Search/Fetch tools and truthful
   reporting when claims or description text is unavailable.
7. Repeat the research, tracing and account-access scenarios in **both Chat and Cowork**.
   Confirm sign-in, token refresh/reconnect, a free non-patent account, denied patent access on
   free accounts, and Pro patent access. Do not infer Pro entitlement from granted OAuth scopes.
8. Ask about optional Document-to-skill/Tabulate and jurisdiction skills. Confirm links are
   offered without claiming those skills are installed or bundled.

## Icon provenance

The Microsoft-sized brand icons were reused from Legalcode's existing local Microsoft 365
scaffold, based on the Legalcode brand mark. Both were visually inspected before reuse.
The 192px color icon places the mark in the central safe area; the 32px outline is white with
a transparent background. SHA-256:

```text
color.png    72ce59692120426ccf243629966d0425688b1fd40613cf3fd8bd9a67ec1d3219
outline.png  75dfc516a2801f0463baab30405fa7815f68fd1eccaedf4d658ad6bd4ef8983b
```

## Microsoft references

- [Build plugins for Copilot Cowork](https://learn.microsoft.com/en-us/microsoft-365/copilot/cowork/cowork-plugin-development)
- [Official manifest 1.29 schema](https://developer.microsoft.com/json-schemas/teams/v1.29/MicrosoftTeams.schema.json)
- [Configure MCP/API plugin authentication](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/api-plugin-authentication)
- [Build a Chat declarative agent with an MCP plugin](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/build-mcp-plugins)
- [Configure DCR authentication](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/plugin-authentication-dynamic-client-registration)
- [OAuth configuration and MCP app restriction](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/plugin-authentication-oauth#use-the-teams-developer-portal)
- [Dynamic tool discovery](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/plugin-dynamic-tool-discovery)

Tenant deployment and public Partner Center submission are separate steps. This repository
provides the package and validation tooling; it does not represent a Microsoft approval.
