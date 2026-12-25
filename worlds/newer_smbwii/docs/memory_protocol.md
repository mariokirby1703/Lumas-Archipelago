0.12.6 uses APSettings flag 65536 to preload /NewerRes/APMusic.bin. APMUS001
has a 16-byte header (magic, version=1, count), followed by sorted 24-byte rows:
u32 course/area/zone key, char alias[20]. Key = ((course*4+area)*64+zone).
Normal and hurry aliases map only to existing local user streams. The mailbox
layout and red-ring event/location indices are unchanged.

0.12.4 appends Hidden Walls at bit 39 (item 1314062631). The high word accepts
bits 0..7 (40 abilities total); higher bits remain rejected. APSettings flag
32768 enables the new lock, absent from old seed settings so legacy passage is
preserved. Existing item IDs, low word and commit/ack layout are unchanged.

# Newer AP mailbox protocol 1

0.12.0 appends ability bits 37/38 (Bone Coaster, Screen Transitions), without
changing any existing bit or mailbox offset. The high ability word accepts bits
0..6 (39 total), rejects higher bits, and uses the existing commit/ack protocol.
APSettings flag bit 14 (16384), extra_interactables, opts new seeds into these
two locks. Legacy settings omit the flag and leave both actions available.
Inventory Power-up ID 0x4E530007 is an ordinary idempotent consumable; old named
stock receipts retain their original semantics.

0.10.0 retains main protocol 1, event extension v4/4296 bytes and the 64-byte
APSettings.bin. Former reserved settings words 52/56/60 now store Darkness,
Earthquake and Autoscroller durations in frames; the existing inverse duration
stays at 48. A zero value keeps the legacy duration fallback. The route-item bits
and event indices do not change. Trap remaining times stay in module state across
map visits, and course-return state distinguishes a real clear from hub travel.
Native save recovery reuses observed event bits; no synthetic network locations
or new persistent Wii save fields are introduced.


0.9.0 keeps main protocol 1 (128 bytes) and APSettings.bin at 64 bytes. Settings
flag 4096 enables regular route locks. NSMWAPE1 version 4 is **4296 bytes**; the
first 4168 bytes preserve every v3 offset. Sixteen u32 request words are appended
at 4168 and sixteen applied words at 4232. Each word stores path bits
64 + 32*word through 95 + 32*word, least-significant bit first. The original
low/high fields still store bits 0-63. The reserved legacy range is 323 bits
(41 special/world rights and 282 legacy regular routes); the capacity is 576 bits.
New layout-2 seeds use 169 of those bits: 41 base rights and 128 complete routes.
All words remain big endian. Progression requests use the same zero-commit/write/
nonzero-commit/acknowledgement ordering as existing masks. Visual refresh compares
all appended applied words as well as the original two. The client accepts v3
(4168 bytes) for old seeds but rejects extended rights against a v3 game and
requests Prepare Seed. The native receipt/event location layout is unchanged.
The seed metadata limit is 64 KiB to accommodate the optional route-name list.


0.8.0 adds consumable IDs 0x4E530006 (Extra Hit) and 0x4E530013-0x4E530017
(Iceblock, Fast Timer, Darkness, Earthquake, Autoscroller). They use the existing
ordered receipt mailbox and wait for an active course. Rights masks, event
extension size/version and APSettings.bin layout are unchanged. Extra Hit charges
and timed effects live in module-owned state and are not serialized into the
native save or the client journal beyond the normal applied-receipt index.


0.7.0 additions retain the mailbox/settings sizes and protocol versions. Ability
rights use 37 bits; path/world rights use 41 bits. APSettings flags add 256
(open regular routes), 512 (separate secret flagpole checks), 1024 (extended hub),
and 2048 (Space Low Gravity lock). Secret-pole indices are 29200-29231. Legacy
seeds omit these flags and retain their prior location/mapping behavior.

The combined Kamek module owns a 128-byte volatile struct, discovered by bounded
signature scanning in Wii MEM1/MEM2. No fixed free-RAM address is reserved.
All scalar fields are big-endian u32. C++ compile-time checks enforce size and
inbox offset. Protocol 0 remains the separate manual diagnostic mode.

| Offset | Bytes | Owner | Field |
| --- | --- | --- | --- |
| 0 | 8 | Game | `NSMWAP01` signature |
| 8 | 4 | Game | Protocol version = 1 |
| 12 | 4 | Game | Struct size = 128 |
| 16 | 16 | Game | Compiled build identity |
| 32 | 16 | Game | SHA-256(seed name) truncated to 16 bytes, for identity matching |
| 48 | 4 | Game | Player slot |
| 52 | 4 | Game | Sequence: odd while updating, even when stable |
| 56 | 4 | Game | Map/stage heartbeat |
| 60 | 4 | Game | State: 0 waiting, 1 normal map safe for consumables, 2 stage |
| 64 | 4 | Game | Native save slot (prototype requires 0, the first slot) |
| 68 | 4 | Game | Palm Beach checked Star Coin bitmask, low three bits |
| 72 | 4 | Game | Last applied one-based AP item index, current native session |
| 76 | 4 | Game | Error: 1 config format, 2 build mismatch, 3 unsupported inbox item |
| 80 | 8 | Game | Session identity from native OSGetTime, high/low u32 |
| 88 | 4 | Game | Event extension pointer |
| 92 | 4 | Game | Event extension size (4112) |
| 96 | 4 | Client | Inbox commit; written last |
| 100 | 4 | Client | One-based AP item index |
| 104 | 4 | Client | Item ID (1-Up = `0x4E530002`) |
| 108 | 8 | Client | Absolute unlock mask, low word then high word |
| 116 | 4 | Client | Unlock commit (zero while changing payload) |
| 120 | 4 | Game | Unlock acknowledgement |
| 124 | 4 | Game | Unlock snapshot initialized |

`APConfig.bin` is 64 bytes: magic `NSMWAPC1` (8), protocol (4), size (4), seed
identity (16), slot (4), build identity (16), gameplay opt-in (4), reserved zeros (8). The map module
loads this through Newer's existing DVD loader. An unconfigured mailbox is not
accepted as a connected game.

The Python reader samples sequence before/after and retries unstable snapshots.
Native updates use PowerPC `sync` barriers. Before delivery the client validates
game ID, mailbox signature/version/size/build/seed/slot, session, heartbeat and
save slot. Only client-owned offsets 96-119 and the extension request are written; payload precedes commit. The native
map thread applies the item only when `mapIsRunning()` and no save write is active,
then acknowledges the index. Duplicate indices never grant another life.

During a level, a native player-execution hook maintains the heartbeat and accepts
absolute unlock masks. 1-Up and Coins work on the map or in a level; other consumables wait for a playable level. The game replaces the effective unlock snapshot
and acknowledges its commit (0.2.1 supports local removal overrides); repeated snapshots cannot grant
consumables. The client preserves monotonic AP ownership separately from persistent local
grant/removal masks. Effective state is `(AP | local_grants) & ~local_removals`,
independently of the consumable cursor.

The optional event extension is `NSMWAPE1`, version 3, size 4168, followed by
1024 big-endian u32 words (32768 bits). Its pointer, size, header and the main
mailbox sequence are validated before/after reading. Only catalogue-known bits
produce locations. Each stage has 64 stable indices: coins 0-2, clear 3, secret 4,
challenge 5, ring instances 6-63. Stage base is `(world * 42 + level) * 64`.
Shop indices are `30000 + shop * 6 + purchase`. IDs add `0x4E540000`.
Checkpoint indices are 28000–28129. Client-owned offsets 4112–4131 hold
path rights (low/high), total AP Star Coins and known shop purchases (low/high).
Game-owned offsets 4132–4151 report wallet total/spent, inverse-control frames,
and effective path rights. The main unlock commit/ack covers the extension request.
APSettings.bin is 64 bytes: APSET001, version/size, option flags, starting world/map/node,
baseline ability/path words, inverse-control duration in frames and three reserved words.
Flagpole tip indices are 29000-29106. Settings flag 32 enables these checks;
flag 64 enables level shuffle. Existing flags 1/2/4/8/16 retain their meanings.
Roulette blocks use indices 31000-31007 and settings flag 128. Missing flag/option
in older seeds means disabled. The event extension size/version stays unchanged.
APLevels.bin contains `APLVL001`, big-endian u32 version 1 and size 856, then
420 big-endian u16 course IDs indexed by physical slot (`world*42+level`).
The table must be a complete permutation; generation also fixes excluded courses.
Old seeds without this option use identity mapping and omit flagpole locations.

Native coin/ring/shop/challenge hooks journal actual events; level clears and
secret exits use native save conditions. See
[save_system.md](save_system.md) for recovery guarantees and limitations.

## DeathLink extension (version 3)

Client-owned u32 at 4152 is a DeathLink request token. The game acknowledges at
4156, counts natural player deaths at 4160 and linked deaths at 4164. These fields
are independent of AP item history. A pending token waits for a playable player;
an already dead player acknowledges it without a second death. Native forced
damage uses the normal death flow. The common player-down hook counts actual
player deaths, excludes inactive/NPC/replay actors, and suppresses outgoing counts
for a linked death. Counters participate in the mailbox sequence lock.

APSettings.flags bit 4 (16) enables DeathLink; the settings file remains 64 bytes.
The client validates version/size/session before writing only the request word.
The client uses CommonClient's DeathLink tags/Bounce API, deduplicates received
source/time pairs, and journals its outgoing counter before sending. Counter
baselines survive a client restart; disconnected/stale deaths are not replayed.

## Clear-controlled route layout (0.11.0)

The 64-byte settings file reserves flags bit 13 (8192) for path_layout=2. It
selects clear-controlled route predicates instead of the legacy segment table;
bit 12 (4096) still enables optional ordinary route locks. Both layouts keep the
same numeric item/transport bit range and 4296-byte gameplay mailbox. The client
continues accepting all 323 legacy bits in journals and writes, even though new
generation exposes fewer route items. Local blue-pipe connectors are exempt from
both lock tables; hub entry branches still use the corresponding world bits.

0.12.7 uses settings flag bit 17 (`yoshi_house`) for the new route/coloured pipe
behavior. `1-1 to 1-Yoshi Path` is item 0x4E550100, transport bit 323, appended
after all legacy bits. It gates YoshiIsland paths 1/2/3 after grouped route rules.
Yoshi House pipe indices are course 40's base +6..+9, in yellow/green/red/blue
order, recorded only after entering the respective destination room.
House success uses base+5 and SaveBlock condition 0x400 (on house courses only).
Normal/secret native house-used flags are cleared on return unless success was
recorded; success restores native normal-clear state and survives offline restarts.

0.12.8 passes the actual zone-record pointer from the native music query into
APMusicForUse, which finds its loaded course/area instead of trusting the current
stage area during transitions. APMUS001 keys/layout stay unchanged; repeated
course/theme aliases are valid. Runtime hijacker reuse compares alias contents.
APRing metadata appends its authored event number; native eighth-coin completion
can match an event-spawned/unique course group if the activating actor is gone.
Location IDs are unchanged. Open World dependencies are derived from original
map conditions in data/open_dependencies.json; native OR terms use the existing
absolute path ownership masks. No mailbox/settings schema change is needed.

## 0.12.10 local form control and savestate reconciliation

The 128-byte main mailbox and event offsets through 4295 are unchanged.
Event version 5 has size 4312, appending four big-endian u32 fields:

| Offset | Owner | Meaning |
| --- | --- | --- |
| 4296 | client | Local command commit token; write zero, payload, token last |
| 4300 | client | Form: 0 small, 1 mushroom, 2 fire, 3 mini, 4 propeller, 5 penguin, 6 ice, 7 hammer, 8 Star |
| 4304 | native | Acknowledged local token |
| 4308 | native | Result: 1 accepted/applied, 2 invalid value |

The native handler runs on the main thread in an active course, waiting for a
ready player and running timer. It uses existing native transformation/Star APIs,
bypasses unlock ownership for this deliberate local override, and never changes
AP item indices, unlock masks, inventory or check bits. It does not write engine
RAM from Python. Duplicate tokens are idempotent. Non-Star forms end a Star effect.

Clients still read v3/4168 and v4/4296 events. Only the explicit previous native
build 597136e9599dd7a9695b1bebf25324ec is additionally accepted for old savestates;
seed digest and slot checks remain mandatory. Older events cannot execute /set.

The durable journal retains checked locations and ownership across restores.
Backward applied/heartbeat/sequence counters, or a return to a previously known
session, rewind the delivery cursor to the restored native index. Progression
receipts are batched after absolute-state acknowledgement; consumables retain
intent/native-ack delivery. An unknown fresh session retains completed receipts
and rebinds an interrupted pending delivery. Up to 32 seen sessions are retained.
A pre-write counter check retries a restore racing with item delivery. Absolute
unlock writes are reissued if a state restores an older request commit, so local
give/remove overrides cannot remain stuck waiting for an obsolete acknowledgement.
