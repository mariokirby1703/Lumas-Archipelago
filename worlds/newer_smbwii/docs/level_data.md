# Local level data

`tools/inspect_installation.py` reads and hashes every file in both supplied
input directories. It writes ignored `local/installation-inventory.json`, with
relative paths, byte counts, SHA-256 digests and extracted LevelInfo entries.
These are local observations, not independently authenticated release hashes.

Layout verified against pinned `Kamek/src/levelinfo.h` and `levelinfo.cpp`:
big-endian header magic, section count and absolute section offsets; each section
has a u32 count and 12-byte entries (`6B`, `H`, `I`). Entries expose world/level
slots, display numbers, name length, reserved byte, flags and absolute name
offset. Names use Newer's byte bias of 0xD0, including the zero terminator.
The extractor bounds-checks tables and names and verifies termination.

Flags verified in `UpdateFSStars()`: bit 1 (`2`) indicates level entries,
`0x10` normal exits, `0x20` secret exits. Display metadata also includes
non-level rows. Boss/shop/switch classification is **not** inferred from names.
The initial local extraction yields **207 entries**, not 207 playable levels.
Raw metadata stays local until a redistribution policy and final ID scheme are
reviewed. No real level locations are exposed by this diagnostic APWorld.
