> **0.3.1:** See [current options, items and map behavior](expansion.md). New YAML choices require a new seed; released 0.3.0 seeds can receive the save/swim fixes by preparing them again. Notes below include historical details.

# Current update: 0.2.1

Local give/remove overrides, intro skipping and the actual shell pickup gate are
implemented. Existing 0.2.0 seeds keep their server identity and save/journal paths.
76 Python tests, 738 subtests and 217 compiled PAL2 PPC cases pass.
See [local commands](local_commands.md) for behaviour and upgrade details.

The 0.2.0 map mailbox, initially locked mushroom pickup and normal transformation
after a real AP mushroom-unlock receipt were confirmed in Dolphin by the user.
No further manual playtest of 0.2.1 is claimed.

---

# Current status: 0.2.0 gameplay hook prototype

Implemented: 36 unlock items, all eight power-up pickup gates with native duplicate
rewards, stock-menu rejection, movement/Yoshi/interaction gates, AP-owned coloured
palace blocks, immediate native Star Coin hooks, real eighth-red-coin events,
saved clear/secret flags, successful shop purchases and final challenge-house stars.
Warp-hub access paths open independently of first-level/second-world completion.

688 locations come from the supplied v1.30 metadata/stages. No stage binaries,
graphics or music are packaged. There is no reachability logic and no new path
unlock item system yet. Crouch/Slope Slide are separate items.

Validation: 70 Python tests and 738 subtests; 210 actual compiled PAL2 PPC cases in
Unicorn with engine test doubles; all 24 outputs compile for eight variants.
The 0.2.0 movement/power-up/event hooks have not yet been playtested in Dolphin.
The earlier real 0.1.3 hosted test did confirm three immediate Palm Beach checks.

The current native build requires newly generated seed patches and a Dolphin
restart. Existing seeds and their isolated saves are left intact. See
[gameplay testing](gameplay_testing.md) for precise acceptance tests.

---

# Historical 0.1.x implementation record

The following describes the earlier transport prototype; its pending-test statements
are historical and do not override the current status above.

# Launcher/game prototype 0.1.0 — 2026-12-22

Client correction 0.1.3: live inspection of a real running Palm Beach stage
showed `m_isCourseIn=1`. This is not a reason to reject the whole stage; the
observer now checks course-out/replay/credits guards without requiring that
entry flag to be zero. A regression fixture uses the exact observed bytes.
The corrected read-only observer was verified live: `in_level=true`, checked
mask 1, while the native map mask was still zero. Hosted patch server metadata
also now initializes/prefills the connection address.

Client update 0.1.2 adds immediate read-only Palm Beach pickups for the live-verified
PAL disc revision 2. Observed states were `0,4,4`: Mario collected coin 1, coins
2/3 uncollected. Addresses/function bytes come from the pinned reference and
Newer symbols and were checked against the running game. Checks are journaled
before sending; the native game code/build and existing seed identity are unchanged.
Other revisions retain map-confirmed checks. Extra Life application remains map-only.

Patch update 0.1.1 adds the standard player-container download metadata
(`patch_file_ending`, `server`, `procedure`). This fixes HTTP 500 when a webhost
does not have the custom game registered. A regression test executes the actual
WebHost download function with that game absent from its patch registry.
The native build/protocol and existing seeds' slot data are unchanged.

Implemented at the user's request after the baseline toolchain/build phase:

- World/Options Creator Test Mode choice, defaulting to three actual Palm Beach
  Star Coin locations and Extra Life items; no gameplay logic or shuffles.
- Standard Newer SMBW launcher entry, patch-file handler and normal client GUI.
- Setup controls for seed, original disc image/extracted game, Newer ZIP and
  Dolphin, with remembered paths and optional automatic Dolphin start.
- Safe ZIP import, 1,026 supported resource fingerprints and shared resource/code
  caches; per-seed config, external native save redirect and Dolphin descriptor.
- Original combined Kamek module built in an isolated source copy for eight
  variants. No competing loader or original input modification.
- Bound dynamic mailbox discovery, saved coin-flag checks on map return,
  game-owned Extra Life application on the normal map, native acknowledgement
  and conservative durable consumable recovery.
- Packaging of the combined MIT-licensed code and required Newer notices; no
  proprietary assets or compiler files.

The unchanged baseline and combined builds passed. Unit tests cover generation,
ZIP/path validation, caching, isolation, mailbox layout/identity, owned inbox
writes and interrupted/repeated item delivery. The actual supplied Newer files
were zipped locally, imported through the real installer and used to create a
seed installation. The setup GUI was rendered and inspected.
The package was also installed in the existing `C:/ProgramData/Archipelago`
installation; its frozen 0.6.8 launcher successfully invoked the Newer client
and prepared the cached seed using Python 3.13.
Its frozen generator also generated a gameplay seed. The source Options Creator
selected the world and exported a YAML through its normal export function;
the test supplied the save-dialog destination rather than manually operating it.

A real AP server with the real client and a **simulated mailbox** registered
three game-derived flags, returned three Extra Life items, acknowledged them
and survived client reconnect without applying them again. This test does not
execute the native C++ actions.

A separate actual Dolphin 2606a smoke boot used the generated descriptor, the
supplied extracted PAL copy and a fresh private emulator profile. Dolphin stayed
running, its guest game ID was SMNP01 and the AP module's signature was present
in RAM. This confirms boot/loader integration, not configured map execution.

Still requiring hands-on validation: load AP save slot 1, reach the map and bind
the mailbox, collect Palm Beach coins and clear the level, receive an actual
native life, save/reload and reconnect. See [setup.md](setup.md). The first checks
are intentionally committed on map return after a clear, not at pickup time.
Other regions are compiled and remain gameplay-untested.

The item journal guarantees conservative at-most-once dispatch/recovery, not
transactional persistence of lives through arbitrary native save loss. Save
normally before closing; do not use savestates to roll AP history backward.
