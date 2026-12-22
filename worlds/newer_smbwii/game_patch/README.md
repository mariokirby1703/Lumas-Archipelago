# Combined Newer/AP game code

`ap_main.cpp` is the original minimal AP module. `tools/build_game_patch.py`
builds it in an isolated copy of the exact pinned Newer source and inserts one
`APMapTick(mapIsRunning())` call into Koopatlas execution after its readiness check.
No original source checkout or mod resource is edited.

The module loads APConfig, publishes a versioned dynamic mailbox, reads Palm
Beach's existing confirmed Star Coin flags and applies Extra Life items on the
normal map. It writes no unknown native save padding. See the protocol/save docs.

`newer_ap_code.zip` contains 24 combined System/DLCode/DLRelocs outputs, a hash
manifest and the Newer MIT license. It contains no Nintendo/level/graphic/music
resources or proprietary compiler files. `LICENSE-Newer.txt` must accompany this
compiled Newer-derived code. Build identity is tied to the AP source/hook revision
and pinned upstream commit, and every seed/client must match it.

All eight variants compile. PAL descriptor boot and signature loading were
observed in Dolphin. Native map execution, pickup/item/save behavior remain
experimental until the manual test matrix passes.
