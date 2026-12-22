# Options

**Test Mode**:

- **Star Coins** (default): three Palm Beach Star Coin checks, committed after
  level clear/map return; three Extra Life items, applied on the normal map.
  The minimal test goal receives/applies all three items. No randomizer logic.
- **Diagnostic**: manual `/check N` locations and Diagnostic Receipt items,
  without Dolphin or an installed game. The manual command is unavailable in
  Star Coins mode.

**Diagnostic Checks**: 1–16, default 3. Used only in Diagnostic mode.

Normal AP common options are inherited. No unimplemented gameplay shuffles,
power-up, DeathLink, shop, difficulty or full-game goal options are exposed.
Client file paths, cache and auto-start are local setup preferences, not YAML
settings. Options Creator discovers this world's options normally.
