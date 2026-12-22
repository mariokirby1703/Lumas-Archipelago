> **0.3.4:** See [current options, items and map behavior](docs/expansion.md). New YAML choices require a new seed; released 0.3.0/0.3.1 seeds can be prepared again without changing their item pools. Notes below include historical details.

# Newer Super Mario Bros. Wii - Archipelago prototype

Version **0.2.1** includes local `/give` and `/remove` commands, intro skipping
and the corrected shell Grab hook. See [local commands](docs/local_commands.md).

The **Gameplay** test mode adds a **Gameplay** test mode with 36 independent unlock items
and 688 locations: 384 Star Coins, 132 level clears, 17 secret exits,
87 red-ring challenges, 60 shop purchase slots and eight challenge houses.
The Options Creator, launcher client, validated Newer ZIP cache and isolated
Dolphin seed installations remain available.

Locked power-up pickups take the native duplicate reward path, without changing
Mario's current form. Stock-menu use is rejected while locked. Movement,
Yoshi and interaction unlocks are delivered during a level and reconstructed
from the AP item history/journal after restart. Extra Lives remain map-only.
Blue warp-hub access paths open immediately; ordinary secret-exit paths retain
their native conditions until the later path-item implementation.

**Experimental, no reachability logic.** A random seed can lock itself. Use a
controlled test multiworld, starting inventory or host-enabled item cheats.
Goal: receive all 36 unlocks. Crouch and Slope Slide are separate items.

The native patch compiled for eight variants. 76 Python tests (738 subtests)
and 217 compiled PAL2 PowerPC cases passed. The new hooks still require a
hands-on Dolphin playtest; automated PPC tests use explicit engine test doubles.
The earlier 0.1.3 Palm Beach checks were confirmed in a real hosted room.

**Restart Dolphin after preparing the updated patch.** Existing 0.2.0 seeds
keep their server/save/journal through an explicit compatible upgrade. A 0.1.x
seed still requires regeneration. Start with [gameplay testing](docs/gameplay_testing.md) and
[setup](docs/setup.md).

Build from repository root:

```powershell
.venv/Scripts/python.exe worlds/newer_smbwii/build_apworld.py
```

## Layout

| Path | Purpose |
| --- | --- |
| `__init__.py`, `Items.py`, `Locations.py`, `Options.py`, `Regions.py`, `Rules.py` | AP generation and minimal transport-test goal |
| `Patch.py`, `protocol.py` | Seed container and versioned mailbox ABI |
| `Installer.py` | ZIP validation, shared caches, seed XML/descriptor, Dolphin launch |
| `client/` | AP client, setup tab, Dolphin transport, durable item journal |
| `game_patch/` | Original AP C++, compiled combined MIT-licensed Newer/AP code and Newer license |
| `data/`, `manifests/` | Build identity, code/resource fingerprints and pinned references |
| `tools/`, `test/` | Build/research tools and automated checks |
| `notes/`, `vendor/`, `local/`, `dist/` | Ignored private inputs, research checkouts, local tests and output |

The APWorld includes compiled MIT-licensed game code, never Nintendo game files,
Newer graphics/music/levels, compiler binaries, licenses for the compiler or saves.
