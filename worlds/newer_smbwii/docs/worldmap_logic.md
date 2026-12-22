> **0.3.1:** See [current options, items and map behavior](expansion.md). New YAML choices require a new seed; released 0.3.0 seeds can receive the save/swim fixes by preparing them again. Notes below include historical details.

# Koopatlas research

Pinned `Kamek/src/koopatlas/pathmanager.cpp` calls `unlockPaths()` during path
manager initialization and later transitions. It evaluates a byte stream using
`evaluateUnlockCondition()`: type 0 has Star Coin comparisons (total/unspent)
and constant true; type 1 tests normal/secret level clear; types 2/3 recursively
combine terms with AND/OR. These are source observations, not an extracted
complete graph. `core.cpp::startLevel(dLevelInfo_c::entry_s*)` is the Newer
level entry point. `mapdata.h` defines the map structures to investigate next.

No `.kpbin` parser or gameplay access rules exist yet. Resource paths are
available in the local inventory. Implement a bounded extractor with provenance
and verify nodes, transitions and conditions before assigning real AP IDs.
Do not substitute the original game's world map for Koopatlas.
