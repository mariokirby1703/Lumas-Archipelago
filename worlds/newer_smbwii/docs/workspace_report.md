# First workspace phase report — 2026-12-22

Historical workspace-phase report. **Follow-up:** the user subsequently requested
automatic dependency installation. That completed and the baseline now builds
successfully. See [toolchain_setup.md](toolchain_setup.md) for the current result;
the initial missing-toolchain findings below describe the earlier state.
The later 0.1.0 launcher/game prototype is documented in
[prototype_status.md](prototype_status.md); this report is not its current status.

## Branch and scope

Used the already active **Newer-Super-Mario-Bros-Wii-AP** branch. No other world
was edited. No commit/push was created. Original game/mod inputs were only read.

## References

- Newer `cw`: `95ba24b0babd457333b9daf7067c8248ec8e34f5`.
- NSMBW AP `NSMBW`: `e5748ea267574174c5c39bfa556a1b8149435c8c`.
- User's Sonic branch: `72f48cab3b55e1ea361b9198bfb5277a217d0393`.

Both external reference repositories are complete local shallow checkouts under
ignored `vendor/`; Sonic references were read from the existing Git ref. The
research produced an initial feature matrix and an exhaustive inventory of all
66 declared NSMBW option fields, not a complete runtime audit of both projects.
No reference source or binary was copied into the Newer APWorld.

## Created components

- Conventional `__init__.py`, `Items.py`, `Locations.py`, `Options.py`,
  `Regions.py`, `Rules.py`, package metadata and diagnostic YAML.
- Real CommonClient-based client, launcher integration, seed/slot checks,
  `/status`, `/check N`, receipt processing and diagnostic goal status.
- `.apnewersmbw` seed-only container with bounded allowlisted contents.
- Explicitly blocked game installer and an installation-planning function.
- Deterministic APWorld builder with an explicit distribution allowlist.
- Read-only complete input inventory and bounded LevelInfo metadata extractor.
- Pinned-source baseline build preflight/wrapper and separate build requirements.
- Actual MultiServer smoke-test tool and automated World/client/container tests.
- Game-patch extension boundary, compatibility/upstream manifests, architecture,
  build, setup, save/protocol plans, feature matrix, roadmap and other docs.

All new files are under `worlds/newer_smbwii/`. The private `notes/` asset
directories, `vendor/`, `local/`, generated seeds and `dist/` are excluded from
Git. The APWorld contains no disc assets, Newer resources or compiler files.

## Observed inputs

The original Wii boot header identifies PAL `SMNP01`, disc revision byte **2**.
Newer's version file declares **1.30**, built **16/11/2021 23:20**. Inventory
read and SHA-256-hashed all **1,272** vanilla files (**553,425,443** bytes) and
**1,027** mod files (**586,268,934** bytes). Inventory and all 207 extracted
LevelInfo metadata entries are in `local/installation-inventory.json`.

The actual Newer XML contains **34** memory patches, **38** folder mappings and
**zero active** savegame redirects. No second loader was grafted onto it.
All 24 region/revision code/relocation/system files expected by upstream exist
locally. These observations do not authenticate the official release or prove
compatibility with the pinned source.

## Executed validation

The tests passed: **28 tests plus 25 subtests**. Seed generation with numeric
seed 12345 produced `local/generated/AP_13515657874892102023.zip`.
The generated archive was used by the actual repository `MultiServer.py`, bound
to localhost. The real Newer client context authenticated, manually sent three
LocationChecks, received three Diagnostic Receipts, confirmed duplicate-check
deduplication and restored identical history in a fresh client connection. The
server logged successful diagnostic goal completion. Evidence is in ignored
`local/server-smoke-result.json` and `local/smoke-server.log`.

The development APWorld is generated at `dist/newer_smbwii.apworld`.
The package builder is deterministic and its member allowlist is tested.
World and client imports directly from the archive passed in a fresh interpreter.
See [testing.md](testing.md) for reproduction commands and the outstanding
Dolphin test matrix.

## Blocked and untested work

**No Newer or AP game binary was compiled, and no Dolphin test was run.** The
project environment lacks pyelftools, devkitPPC at upstream's default location,
the licensed CodeWarrior compiler/assembler in Kamek's expected directory, and
license configuration. The source/resource compatibility milestone is unpassed.
Per the supplied specification, no AP C++ hook was added before a successful
unmodified build.

Consequently, there is no real ingame check detection, actual extra-life item,
game mailbox/Dolphin connection, persistent AP native save, usable game patch,
resource-cache installer or game launch descriptor. Installer planning is not an
installable patch. Gameplay logic, gameplay options, DeathLink and shops remain
deferred. No inactive gameplay option is exposed as working.

The repository emitted its existing optional `_speedups` fallback warning and
Python-version warning. The pure-Python fallback still generated and served the
diagnostic successfully. The GUI and a separately installed APWorld instance
have not been manually tested.

## Next milestone

Follow [build.md](build.md): provide the licensed toolchain, install the Python
build dependencies, run the preflight and compile unmodified Newer. Establish
the exact v1.30 source/resource match, then boot a separate PAL baseline in
Dolphin. Only then add the combined AP module and validate one genuine
check → server → actual extra life roundtrip with save/reload.

[setup.md](setup.md) gives the immediately usable server diagnostic steps and
the explicit remaining PAL/Dolphin development sequence.
