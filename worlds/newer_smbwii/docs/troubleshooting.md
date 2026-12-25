# Troubleshooting

- **Waiting for AP world map:** launch the prepared descriptor, load native AP
  save slot 1 and reach the world map. The mailbox config/heartbeat starts there.
  Ordinary Newer/vanilla and unconfigured title scenes are not connected games.
- **Incorrect seed/slot/protocol:** open the `.apnewersmbw` belonging to the
  server seed and slot, using the APWorld that generated it. Regenerate after an
  incompatible game-code update. Do not edit identities to bypass validation.
- **No immediate pickup check:** the prototype checks confirmed coins after
  clearing Palm Beach and returning to the map. A failed attempt does not count.
- **Waiting for items during a level/menu:** normal behavior; game actions are
  queued until the normal map is active and no native save write is happening.
- **Manual check rejected:** `/check` is diagnostic-mode only. It cannot spoof
  Star Coin checks in a gameplay seed.
- **Changed/missing Newer resource:** choose the clean supported v1.30 ZIP again.
  Do not point the importer at an already modified Newer installation.
- **Savestate / journal rollback:** 0.12.10 resumes automatically. Update the
  client and keep the seed journal; see save_system.md. `/discard_pending` is
  only an explicit way to skip a pending receipt, not required for savestates.
- **Build BLOCKED:** read `local/build-preflight.json` and `build.md`; supplying
  Newer resource binaries does not supply the compiler or its license.
- **No archive in dist:** run `build_apworld.py`. Game input files must never be
  added to the allowlist to fix a packaging issue.
- **Duplicate game registration:** use either the source checkout or an installed
  APWorld archive, not both in the same Archipelago installation.
- **LocationStore speedups warning:** this repository can fall back to its Python
  implementation; it is unrelated to the Newer game toolchain.
