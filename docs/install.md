# Install and connect

For a new repository:

1. install the selected package or source build;
2. run `span-install` for ordinary use, or use [governed installation](#governed-installation-beta-5)
   with the approved classification for governed use;
3. verify the installation and reconnect your coding agent;
4. resolve any returned semantic obligations before governed work; and
5. start a real task with [First investigation](onboarding-runbook.md).

Ordinary registration leaves a new repository UNCONFIGURED. For the required
participation state and next action, see [Using Span](usage.md#before-governed-work-resolve-functional-pyramid-participation).

## Requirements

The verified runtime platform is Linux with Python 3.12 or newer. The
installer no longer requires a structural indexing provider or Node/npm for
ordinary Span setup. Supply any prerequisites required by your selected coding
agent; Node and npm are also used by contributor verification lanes.

macOS and Windows paths are reserved but are not currently verified.

## Install Span

Install the published package (use a source checkout below for an unreleased
candidate):

```bash
pipx install span-mcp        # or: pip install span-mcp
```

For a published beta, select the exact package version from the
[changelog](../CHANGELOG.md) instead of relying on default stable-version
selection, for example `pipx install 'span-mcp==1.0.0b6'` once that version is
published. For an existing pipx installation, upgrade to the selected version.

Then register and provision the repository:

```bash
span-install --repo <TARGET_REPO>
```

You may repeat `--repo` to install Span for several repositories in one
installation.

If `--data-dir` is omitted, Span uses the platform default. On Linux:

```text
~/.local/share/span/data
```

To choose it explicitly:

```bash
span-install \
  --repo <TARGET_REPO> \
  --data-dir <DATA_DIR>
```

Preview installation without changing anything:

```bash
span-install \
  --repo <TARGET_REPO> \
  --dry-run
```

The canonical repository ID is the selected repository root's basename. Keep
that identity available for lifecycle operations and administration.

### From a source checkout

Contributors, and anyone pinning to a commit, can install from the repository
root:

```bash
git clone https://github.com/pontivus-com/span.git
cd span
python3 scripts/install-span.py \
  --repo <TARGET_REPO> \
  --data-dir <DATA_DIR>
```

A source checkout installs the runtime from that checkout. Select the intended
commit or release tag before running the installer. A package install uses the
released package and its bundled lifecycle guidance. Verification
reports the revision observed in the installed build. Matching version numbers
alone do not establish that two builds are identical. If the build cannot be
verified, reinstall the requested revision and verify again.

## Verify the installation

Run:

```bash
span-install --verify-only
span-mcp --help
```

`--verify-only` is read-only. It reports runtime/store readiness and the host
registration information Span can inspect without changing the installation.

When run without `--repo`, readiness uses the repository bindings retained in
the current install receipt. An explicit repository selection narrows the
readiness observation, not the installed host command's retained repository
bindings. For a custom installation, supply the same `--bin-dir`, `--venv-dir` and `--data-dir` used
during installation. Managed host entries use the configured absolute
executable location, not another Span executable earlier on `PATH`. Verification
checks that this location identifies the requested runtime.

After installer-driven MCP registration changes, reconnect or restart the
coding-agent host. If the complete Span tool set is not available, start a
fresh session. Registration alone is not proof of live tool availability.

Verification reports the observed runtime, repository/governance readiness and
requested integration assets separately. A failed required integration is an
outstanding operational action even if participation was accepted. Required
effect failure prevents successful completion and makes verification exit
unsuccessfully. Incomplete ordinary setup retains its exact build, input and
artifact decisions in the existing receipt; resume the same installation
before changing the selection, removing integration assets or restoring data.
Excluded integrations are not required. Native reconnection remains a separate
check.
Successful verification does not mean Span already understands the repository.

The `activation_readiness` diagnostic distinguishes healthy participation or
ordinary descriptive use (`not_required`), intended governed initialization
(`requires_governed_install`), observed defects (`requires_repair`), incomplete
observation (`unavailable`) and pending setup/restore (`pending_recovery`).
A healthy ACTIVE instance does not need another initialization. Verification
of a selected ACTIVE member observes its complete retained instance.

Continue with [First investigation](onboarding-runbook.md). After the first
end-to-end workflow, use [Using Span](usage.md) for ordinary work.

## Connect your coding agent

Span runs locally over stdio.

Managed registration, skills, and lifecycle-hook integration exist for Codex,
OpenCode, and Claude Code. Other MCP hosts can connect to the stdio server
manually.

Registration and verified live model delivery are different claims. See
[host status](../integrations/hosts/triggers.md) for the current delivery
evidence.

### Codex

Register Span:

```bash
codex mcp add span -- \
  span-mcp \
  --data-dir <DATA_DIR> \
  --repo <TARGET_REPO>
```

Then verify the registration:

```bash
codex mcp list
```

Use the absolute path to `span-mcp` if it is not on Codex's `PATH`.
The installer and doctor inspect the documented user-level
`mcp_servers.span` entry in `$CODEX_HOME/config.toml` (default
`~/.codex/config.toml`) without invoking a connected agent. An exact matching
owner-managed entry is read-only; replacement and removal require the
selected installation's retained command and artifact identity. This
observation does not prove project-level overrides or native connection.

### Claude Code

The installer can register Span at Claude Code user scope. The equivalent
registration command is:

```bash
claude mcp add --scope user --transport stdio span -- \
  span-mcp \
  --data-dir <DATA_DIR> \
  --repo <TARGET_REPO>
```

`span-install` selects Claude automatically when its CLI or host footprint is
present. Use `--with-claude` or `--no-claude` to make that choice explicit.

Report-only lifecycle hooks require an existing
`~/.claude/settings.json` when selected; prepare that configuration or explicitly
exclude hook wiring before installation. Foreign settings and hooks are preserved. Existing
`~/.claude` roots can receive the canonical Span skills.

`--uninstall` removes only the selected installation's proved owned user-scope
registration, hook entries and skills; see [Remove or purge](#remove-or-purge).

Claude registration and health can be inspected, but authenticated model
delivery remains a separate verification claim.

### OpenCode

The installer can configure OpenCode automatically.

For a fresh install, the default plugin scope is `global`. When no explicit
MCP path is supplied and no local `./opencode.json` exists, the installer uses
the global `~/.config/opencode/opencode.json` for both the Span lifecycle
plugin and MCP registration.

The supported manual entry is:

```json
{
  "mcp": {
    "servers": {
      "span": {
        "type": "local",
        "command": [
          "span-mcp",
          "--data-dir",
          "<DATA_DIR>",
          "--repo",
          "<TARGET_REPO>"
        ],
        "codemode": false
      }
    }
  }
}
```

`disabled` may be omitted or set to `false`.

Only `mcp.servers.span` is the supported manual registration shape. The older
flat `mcp.span` form is not supported.

OpenCode exposes Span's `ask`, `record`, and `reconsider` tools directly.
Its code-mode sandbox does not include MCP tools, so call the Span MCP tools
directly rather than routing them through code-mode execution.

Reload OpenCode after changing its MCP configuration.

For plugin scope, path selection, relocation, and upgrade rules, see
[Advanced OpenCode configuration](#advanced-opencode-configuration).

## Governed installation (Beta-5)

Provide the repository-owned Functional Pyramid classification document described
in [lifecycle §7.1](lifecycle-contract.md#71-functional-pyramid-initializationadoption-lifecycle)
and [technical design §17.2](technical-design.md#172-functional-pyramid-initialization-import).
Use the approved Version-2 classification for each selected member. See the
[worked domain-coverage example](functional-pyramid-example.md) before preparing
that input. Run:

```bash
span-install --repo /work/repo-a \
  --functional-pyramid-classification-file repo-a /work/repo-a/.span/functional-pyramid-classification.json
```

For multiple members, repeat `--repo` and the classification mapping for each
explicitly selected member. Span performs all mechanical initialization and
reports the verified outcome or exact blocker/semantic-effect handoff. Do not
prepare or commit derived declaration, bootstrap or binding files or issue a
separate activation command. Ordinary installation without governed input
remains non-activating. The Version-2 classification maps each canonical document to its explicit
coverage branches. The generated Version-4 sources and Version-2 navigation
bootstrap are internal;
there is no raw bootstrap setup option or fresh MCP activation path.

## Optional ordinary project-authority configuration

Use this independent input for explicit ordinary authority seeds or bindings.
Do not provide a competing authority-binding input for a governed member.

Authority input is repository-qualified:

```bash
span-install \
  --repo /work/repo-a \
  --repo /work/repo-b \
  --authority-seeds-file repo-a /config/repo-a-seeds.json \
  --authority-bindings-file repo-b /config/repo-b-bindings.json \
  --data-dir <DATA_DIR>
```

Each seeds file is a strict JSON list of canonical `EvidenceRef` values. Each
bindings file is a strict JSON list of canonical `AuthorityBinding` values.

The repository ID in every item must match the repository-qualified CLI
mapping, and every locator must resolve inside the selected repository root.
Duplicate mappings, unselected repository IDs, malformed canonical content,
identity mismatches, or unknown locators are rejected rather than guessed.

For each repository and authority family:

- no mapping preserves the configured value;
- a mapped `[]` clears it; and
- a mapped non-empty list replaces it exactly.

The receipt retains the reviewed input path and fingerprint for both authority
families, including explicit empty lists. Omission preserves that provenance.
Verification compares declared seed coordinates with resolved installed seed
references and exact canonical binding values with installed bindings.
Lifecycle source currency remains separate from configuration identity.

All deterministic decoding, routing and exact repository-qualified authority
validation completes before pending setup publication, generated declaration
publication or repository-store mutation. The complete configuration is the
validation unit: evidence-delivery pagination does not limit administrative
authority capacity. Do not batch or reduce governance to fit a query budget.

Ordinary provisioning does not activate Functional Pyramid participation.
Explicit governed installation continues through the initialization contract
above; registration by itself is not governed initialization completion.

## What installation provisions

The installer provisions Span's runtime environment, executable links,
repository stores, lifecycle guidance and selected host integration. Navigation
belongs to the host's normal source tools. For earlier managed index artifacts,
follow [legacy index retirement](#legacy-index-retirement-beta-5-maintenance).

`--verify-only` is observational and never initializes or rebuilds.

The MCP runtime itself does not edit target source, invoke an LLM, choose a
model, store provider credentials, or run application tests. For installer
ownership and owner preparation see the [administrative boundary](lifecycle-contract.md#5-the-internal-boundary).
If a canonical governing file (including AGENTS.md when it is authority)
needs lifecycle guidance changed, the owner prepares and approves that file
before the affected installation. Span manages only authorized noncanonical
integration artifacts.

## Advanced OpenCode configuration

OpenCode MCP configuration selection follows this precedence:

1. explicit `--opencode-config PATH`;
2. the prior install receipt's MCP path when upgrading;
3. local `./opencode.json` when present;
4. global `~/.config/opencode/opencode.json` when the effective plugin scope
   is `global`;
5. no MCP selection for `local` or `none` scope without an explicit or local
   path.

`--no-hooks` skips lifecycle hook/plugin wiring only. It does not skip MCP
server registration or erase the chosen plugin scope. `--no-codex` and
`--no-claude` exclude all integration for the named host, including registration,
hooks and skills; other enabled hosts remain unaffected. For isolation, use
isolated host configuration locations as well as isolated runtime/data
directories; scope none is not an isolation switch. Existing foreign or
unverifiable host ownership requires operator reconciliation before mutation.

Selected paths are stored as absolute receipt identities. A later bare install
therefore reuses the recorded MCP file. An explicit path changes the selection;
after the new registration succeeds, the previous recorded Span registration is
removed.

Before an explicit relocation, a prior receipt-owned file that contains Span's
registration must be valid JSON and writable. If that preflight fails, the new
configuration is not created.

The installer manages the Span lifecycle plugin under an explicit scope:

| Scope | Global `opencode.json` | Span data-root plugin | Targets passed with `--repo` | Receipt target not selected | Unregistered repos | User-managed global dirs |
| --- | --- | --- | --- | --- | --- | --- |
| `global` | update | update | report Span-owned copies as conflicts | read-only; conflict if present | never | report; conflict if present |
| `local` | remove Span-owned entry | remove Span-owned dir | report only | read-only; report only | never | report only |
| `none` | remove Span-owned entry | remove Span-owned dir | report only | read-only; report only | never | report only |

An explicit scope wins. Otherwise a fresh install defaults to `global`
and prints that choice; an upgrade uses the scope in the install receipt.
Same-input pending recovery preserves its recorded selection. These rules
also apply with `--no-hooks`. If an existing receipt does not identify an
unambiguous scope, rerun with:

```text
--opencode-plugin-scope global|local|none
```

The installer does not infer scope from incidental files on disk.

Under `global`, the installer deploys the plugin under
`<DATA_DIR>/../../opencode-plugin` and registers that directory once in the
global OpenCode configuration. It does not write the plugin into a target
repository.

A Span plugin already found under a selected target's
`.opencode/plugins` is reported as a conflict and left untouched.

Under `local` and `none`, target plugins are user-managed. When hook wiring
is enabled, Span removes only the selected installation's proved owned global
registration and data-root plugin, reports local copies, and leaves the
target untouched. With hooks disabled those effects are skipped.

The current installer does not perform obsolete target-plugin compatibility
migration.

The plugin waits a bounded three seconds at prompt admission for the local MCP
connection so the first model request can see the Span tools. It also provides
lifecycle notices for registered operational repositories. Correctness does not
depend on those notices being delivered.

## Upgrade an existing installation

Upgrade the package or pin the intended source checkout, then check the
[store transition requirements](#upgrade-an-existing-store) before re-running
`span-install`. Preserve a verified backup before an offline transition.

For OpenCode, the installer reuses the receipt's recorded MCP and plugin
configuration paths. If an upgrade receipt has no unambiguous plugin scope,
supply `--opencode-plugin-scope global|local|none`.

Use:

```bash
span-install --verify-only
```

to inspect the resulting registration, scope, packaged build and complete
advertised input/output schema identity, then restart the coding-agent host
after configuration changes. Configuration verification does not observe
native host reconnection.

A package upgrade by itself does not imply that older repository-store schemas
have been transitioned. See [Upgrade an existing store](#upgrade-an-existing-store)
when the runtime reports an explicit store transition requirement.

## Back up or recover an installation

Backup, repository-portable deployment, restore, retention, and recovery are
owned by [Backup and recovery](recovery.md).

Use that guide before a store transition or any operation where you need a
restorable artifact. The installer also takes its defined backup before
reinstall mutation according to the recovery contract.

## Remove or purge

Nothing is removed automatically.

To remove Span-owned host integration:

```bash
span-install --uninstall
```

`--uninstall` reverses only proved owned integration effects of the selected
installation: MCP registration, hooks and authorized managed guidance/skills.
It preserves canonical governing files, repository data stores, participation
and unrelated installations. Receipt/recovery facts remain while removal or
accepted obligations are unresolved, including retained participation and
provider-retirement or ordinary-input custody after host integration removal.
A retained receipt keeps the OpenCode configuration selection, not ownership
of removed integrations. Independently recreated artifacts are not owned by
that completed installation. Repeating a completed removal is a no-op.
Unknown ownership or malformed markers require review, not guessing.

To remove one repository's stored runtime data:

```bash
span-install --purge <repository-id>
```

This removes only that repository ID's lifecycle database/SQLite sidecars and
legacy Span-owned structural directory where present and verified. This is
explicit repository removal, not the provider-retirement procedure; never purge
a repository merely to remove obsolete navigation artifacts. Repository IDs containing path separators or traversal
are rejected.

### Legacy index retirement (Beta 5 maintenance)

Use the [legacy navigation artifact retirement procedure](recovery.md#retire-legacy-managed-navigation-artifacts-beta-5-target) to inspect and, after explicit authorization, remove only verified Span-managed legacy provider artifacts.

To inspect unreceipted repository IDs without deleting anything:

```bash
span-install --list-orphans
```

An orphan report means an ID exists on disk but is absent from the current
receipt. It is not proof that the data is unused.

## Upgrade an existing store

Beta 6 keeps repository schema 16 with `beta5-domain-coverage-v1` and
advances the installation store from schema 2 to 3. Opening a store never
migrates it. Before upgrading Beta 5, take a verified full backup and
make the exact accepted declaration sources for each active Functional
Pyramid available. Missing, changed or invalid declarations block conversion.
Restore the verified inputs before retrying.
After conversion, governed revision with approved Version-2 classification
is required for obsolete declarations; conversion itself does not infer authority.

Stop every process using the repository stores. When the installation
Functional Pyramid store exists, run inspect/apply/verify once for the
coordinated set; the command transitions every affected registered repository
and the installation store together. Use the repository ID and root of any
registered member as the trigger. When no installation store exists, run the
phases once for each repository ID:

```bash
span-install --data-dir <DATA_DIR> \
  --transition-store <repository-id> --transition-phase inspect \
  --transition-root <TARGET_REPO>

span-install --data-dir <DATA_DIR> \
  --transition-store <repository-id> --transition-phase apply \
  --transition-root <TARGET_REPO>

span-install --data-dir <DATA_DIR> \
  --transition-store <repository-id> --transition-phase verify \
  --transition-root <TARGET_REPO>
```

`inspect` and `verify` are observational.

For `apply`, supply the root as shown. Coordinated transitions use all
registered roots from the installation receipt. Without an installation
store, the root is required and its basename must match the repository ID.
The command holds exclusive store ownership through
activation, archives a WAL-consistent copy, writes the lossless export/report,
stages and verifies the affected stores, and activates the coordinated set.

The offline transition accepts repository schemas 7 through 15 and prior
schema 16 stores marked `beta5-pub-contract-v1`. A schema 16 repository
already marked `beta5-domain-coverage-v1` needs no repository conversion.
Installation schema 2 requires conversion with either marker. See
[TD §14](technical-design.md#14-offline-schema-transition) for supported
source formats and preservation rules. Obsolete pure-read
continuations must be restarted; accepted receipts and outstanding effects are
preserved.

### What the transition preserves

For schema 14, the Beta-3 transition copies retained semantic, audit, governance,
and route-index state without reinterpretation. It creates zero curation
approvals. A migrated revision that is still support-current therefore begins
as captured/pending knowledge rather than being silently approved for shared
reuse.

For schema 13, durable semantic/audit rows are copied and the repository-local
route dependency index is derived only from already-retained route support.
Functional Pyramid participation, installation receipts, authority support, or
curation approval are not invented.

Earlier supported schemas retain their documented preservation boundaries while
targeting schema 16. Older information that cannot be reconstructed remains in
the transition export rather than being fabricated as current state.

The coordinated apply transitions the affected repository stores and the
installation Functional Pyramid store together. Verify every member before
considering the upgrade complete. Repository transition does not manufacture
participation state.

Historical participation result copies in `install.json` are verified against
the retained installation receipt and replaced by canonical selector-only
references. A historical receipt that retained only exact effect references is
preserved as explicitly unavailable detail, never fabricated into full effects.

### Roll back

Rollback is explicit:

```bash
span-install --data-dir <DATA_DIR> \
  --transition-store <repository-id> --transition-phase rollback
```

Before activation, rollback discards owned staging. After activation,
rollback restores the verified original. If new writes prevent rollback,
preserve the current stores and reconcile those writes before proceeding.

Restart the old binary after rollback.

Transition artifacts live under:

```text
<DATA_DIR>/transitions/<repository-id>/
<DATA_DIR>/installation/transitions/
```

Keep both sets of artifacts, including the archive, export, mapping,
report and restart-safe manifest, until the
new store and installation have been verified and retained according to your
policy.

Known limitation: an idle old process holding no SQLite lock cannot be detected.
Stop old Span processes before transition and rehearse on a disposable copy
before a live upgrade.
