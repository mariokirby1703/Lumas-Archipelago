# Current validation: 0.12.10

## 0.12.10 savestates and local form setting

Native build af2d6221b6cd277c57693e6f4790531d compiles all 24 variant binaries.
213 Python tests pass (4 playable-output tests deselected), with 13,759 subtests.
129,243 emitted PAL2 cases pass, including 49 local form cases. Those exercise
all eight forms and Star with zero unlock ownership, small-form Star removal,
invalid-value rejection, duplicate idempotency, demo waiting and unchanged AP
history/checks. The event extension is verified at version 5/4312.

Watcher tests send a check, load an earlier state, then send another check without
resetting the client/hook. Other tests cover restored-away receipts, durable AP
checks and local overrides, forward states, old known sessions after client
restart, normal fresh boots, frame-counter wrap, reissuing restored unlock
commits, retaining the cached hook through an incomplete frame, progression
batching without skipping the following consumable, local
command commit/ack/retry and a restore racing an item delivery. Explicit previous
native headers remain readable, while wrong seed digests stay rejected.

No live Dolphin test, installed APWorld overwrite or playable seed/patch generation.
Existing seeds remain compatible. For /set, prepare/update the game once and make
fresh test states; old 0.12.8/0.12.9 states retain check synchronization only.

## 0.12.9 coarse world access

Python-only changes; native build remains 597136e9599dd7a9695b1bebf25324ec.
The full suite passes 202 tests with 13,759 subtests (4 playable-output tests
deselected). A subsequently added two-player case also passes; the targeted
world-logic module passes all 10 tests, bringing verified coverage to 203 tests.
In-memory restrictive fills and sphere collection exercise all fourteen starts
with minimal accessibility, confirming a new pass in the starting world, no pass
in its own world, all world passes obtainable and the unchanged Bowser goal.
An explicit Palm Beach/Autumn Plateau swap verifies physical-world ownership;
shops and Yoshi House remain fixed. A two-player fill with different starting
worlds verifies remote progression and both players' world access/victory.
No playable seed/patch was generated. No native rebuild or Dolphin test needed
for this generation-only change. Existing seeds retain their old placements.

## 0.12.8 TODO follow-up

Native build 597136e9599dd7a9695b1bebf25324ec compiles all 24 variant binaries.
193 Python tests pass (4 playable-output tests deselected), with 12,807 subtests.
129,194 emitted PAL2 cases pass, including 575 added world-arrival/secret-road
cases, 124 red-ring cases and 49 music-use cases. The new tests exercise all six
added-world track selections, secret-side-branch grant/removal masks, Pyramid
Castle's native eighth-coin branch with no retained ring, and destination-area
music lookup before the live area field changes. Same-theme zones reuse their
stream without resetting the hijacker; A-to-room-to-A resolves the original alias.

Python regressions verify all reported secret branches, Dragonride event numbering
with unchanged location IDs, native E fade tiles and distinct front/rear blaster
depth. Music preparation balances unique course/theme groups independently per
tempo, retaining stable per-zone lookup keys. Software previews are in
local/hub-review/{Fullmap,WSEL}-v16.png. See notes/sanity_ideas.md for suggestions.
No live Dolphin test, installed APWorld overwrite or playable seed/patch generation.
Existing seeds remain usable; corrected ring names need a new server data package.

## 0.12.7 bundles, houses, coloured pipes and stable camera

Native build 14ec8da253b9d009eef5d26e5b0b0b73 compiles all 24 variant binaries.
190 Python tests pass (4 playable-output tests deselected), with 12,807 subtests.
Tests cover all local bundles and override persistence/reset, unchanged world IDs,
independent/legacy-safe sanity filtering, append-only Yoshi path transport,
map graph/depth and actual wide yellow platform assets.

128,613 emitted PAL2 cases pass: 119,128 grouped routes/shared layers, 4,607 general,
2,460 legacy path, 1,026 hidden-wall/pipe/camera, 806 trap, 309 extra feature,
122 red-ring, 66 house/pipe/secret-tail, 45 music-use, 36 save/camera and 8 return.
The camera tests exercise exact per-frame rates, stable native centre writes,
neighboring-field preservation, demo holds and Bowser's Keep's downward zone.
House tests distinguish failed returns from success, restore saved success without
an AP event, and check all coloured-pipe gates and successful room arrivals.

Software previews: local/hub-review/{Fullmap,SkyCity,Goldwood,WSEL}-v15.png.
No live Dolphin test, installed APWorld overwrite or playable seed/patch generation.
Existing seeds retain their location list. New sanities/Yoshi path require new seeds.

## 0.12.6 Dragonride event rings and notes/TODO completion

Native build b874777364a56653efa5ad789398b77a compiles all 24 binaries.
187 Python tests pass (4 playable-output tests deselected), with 12,597 subtests.
They cover first-marker graphic ownership, faded path endings, preserved cursor
nodes and reciprocal edges, the E platform jump chain and animations, static C
cloud, removed shadow, native pipe halves, and balanced music-use aliases.

128,534 emitted PAL2 cases pass: 119,128 grouped routes/shared layers, 4,607 general
hooks, 2,460 legacy paths, 1,026 hidden-wall/pipe/camera cases, 793 traps, 309 extra
locks/inventory, 122 red-ring cases, 45 music-use cases, 36 camera/save and 8 return
route gates. Red-ring tests exercise all 30 actual Dragonride metadata entries,
failed contacts, locked rings, replay and normal eight-coin completion. The native
contact hook's displaced comparison is verified against the supplied REL.
Music tests validate table bounds/order, DVD transfer padding, actual requested
zone capture with unchanged pending LR, repeated stream reuse and changed-zone
cache invalidation. An integration run constructs 1,473 unique existing-file
music overlays; no audio is generated or played. 682 stage uses receive 87 eligible
looping stereo streams, each occurring 7 or 8 times per independent tempo bag.

Map previews: local/hub-review/*-v13.png. The E platforms alternate to avoid the
native Bob-omb. Native/functional tests and software previews do not replace a
Dolphin playtest of actual music, animation and final rendering. Existing seeds
stay compatible after updating/Prepare Seed; missed old ring contacts are not
fabricated. No playable seed/seed patch or running installation was generated or
overwritten. Completed entries are removed from notes/todo.txt after validation.

## 0.12.5 native pipe halves, themed exits and quiet polling

Build c04039f70531744d05849dbcd305c0bc compiles all 24 native binaries.
183 Python tests pass across the world suite and added logging regression, with
4 playable-output tests deselected and 12,589 subtests. Serialized map checks
cover all reciprocal route IDs, the shorter mainland exits, removed trees,
stone texture, no new ground for E/9, native front/rear doodad differences and
renderer-plane ordering. Both halves share their native position and dimensions.
6,623 emitted PAL2 cases pass: 4,607 general, 878 hidden-wall/pipe/camera,
793 traps, 309 extra locks/inventory and 36 camera/save regressions. The 240
new camera cases check connector travel/arrival, other maps, ordinary paths and
unchanged output coordinates when native following should resume.
Logging tests verify no normal/wait/race log entries, real error deduplication
and continued status display. Software previews use each original tileset and
centred doodad rotation: local/hub-review/hub-v12.png and destination-*-v12.png.
Final animation appearance and camera feel still require a Dolphin playtest.
No playable seed/patch or installed running game was generated/overwritten.

## 0.12.4 Hidden Walls and destination pipe presentation

All 24 native binaries compile as build 16a41e834810efa049e0e3e2ee7c694e.
638 emitted PAL2 cases cover foreground solidity, cave masks, foreground
presence, ownership, seed settings, collision planes, native u64 kind preservation,
the actual entry trampoline and added/native pipe jump-depth predicates.
182 Python tests passed (4 playable-output tests deselected), with 12,589 subtests.
6,383 emitted PAL2 cases passed: 638 new collision/pipe cases, 4,607 general,
793 traps, 309 extra locks/inventory and 36 camera/save regressions.
Map tests assert circular landing tiles, flush
approaches, World 9 placement, pipe-rim alignment, renderer depth and retained
foreground source doodad records. Python tests cover bit 39, legacy settings and
Entrance Locks off precollection. Previews are under local/hub-review/*-v11.png;
these software renders and engine doubles do not establish final Dolphin visuals.
Existing seeds retain free Hidden Walls; the new item requires new generation.
No playable seed/patch or installed running game was generated/overwritten.

## 0.12.3 route modes and World E rocks

Build 9e58880d0fb52b4b8743548952e7972e compiled all 24 native binaries.
181 Python tests passed, with 4 playable-output tests deselected and 12,589
subtests. Canonical progression choices and legacy aliases are verified.
126,008 emitted PAL2 cases cover 118,941 grouped routes/live shared-layer
redraws, 4,607 general hooks/live grants and 2,460 legacy path cases. Grouped
predicates are tested with every native level condition returning zero and
initially open path states: items alone grant routes, missing items close them.
Shared-layer redraw tests exercise grant/removal/regrant with locked later
paths and nodes. Serialized doodad/animation tests include both requested World
E rocks. Software preview: local/hub-review/world-e-v10.png. No Dolphin
playtest or playable seed generation was performed.

## 0.12.2 constant scroll and horizontal wraps

All 24 native binaries compiled, build a0a0bc10b385e52e6489562b4e8ae9d4.
181 Python tests passed (4 playable-output tests deselected), with 12,589 subtests.
5,745 emitted PAL2 cases passed: 4,607 general, 793 traps, 36 camera/save and
309 extra locks/inventory. Tests verify constant 1.25 scroll increments through
120 extra frames, resets and unchanged perpendicular camera input. Wrap tests
cover PLAYER/YOSHI versus another actor, ownership, legacy settings, loop mode,
execution status, both boundaries, untouched Y/Z and emitted hook argument
preservation. The generic area-transition hook is absent; Climb/Swing aliases
retain their item bits. Native normal and mini walking speed tables in the
supplied PAL DOL both start at 1.5 units/frame. These checks use engine doubles;
actual camera feel and level entry still need a Dolphin playtest.

## 0.12.1 terrain depth and pipe landing

User screenshots exposed ground strips in the renderer's foreground plane.
Native drawLayers resets Z to 3500 at PATHS: imported ground now follows PATHS
in the serialized layer list and is drawn before that reset, below Mario (3000)
and course markers (498). Pipe art stays in front for the descent. Regression
tests replay that native layer-depth calculation, check sprite-bottom/landing
alignment, walk/jump/pipe topology, reciprocal links, rounded caps and the optical
white-art centre of the hub's Newer logo. Curated animation phases remain tested.
The six added local routes retain their IDs and native payload. Software previews
and geometry tests do not establish the final Dolphin appearance.

38 targeted map/options/animation/installer tests passed, with 1,867 subtests.
The original native payload remains 0821cd3aae25e696449150778c356639; this release
only rebuilds map overlays and the APWorld. User-edited duration defaults/ranges
are retained. The existing seed and patch remain valid.

## 0.12.0 extra locks, hub animation and TODO fixes

Tests cover 39-bit commit/ack acceptance and out-of-range rejection; locked,
unlocked and legacy-default coaster/transition behavior; blocked transition
entry preserving actor memory; random stock distribution, replay rejection and
stock sentinels. Source doodad curves, motion scaling, timing and opacity phases
are checked against serialized generated maps. Options tests verify the two new
locks use the requested existing categories and random inventory replaces the
named filler pool. Native camera tests verify unchanged perpendicular input and
mode, takeover offset, acceleration/death reset, authored-camera veto, paused
duration and no render-matrix writes. Live map updates have no native pan/fade
call; renderer tests exercise the emitted radial mask with engine/math doubles.
These are functional native-code tests and software previews, not a Dolphin
playtest. Check actual native camera behavior, loading, movement and final visual
layering after Prepare Seed. No seed/seed patch or running installation is changed.

Final build 0821cd3aae25e696449150778c356639: 24 binaries compiled; 179 Python
tests passed, 4 playable-output tests deselected and 12,589 subtests passed.
126,976 emitted PAL2 cases passed: 118,932 grouped routes, 4,607 general hooks,
2,460 legacy routes, 673 trap cases, 36 camera/save regressions and 268 extra
lock/random-inventory cases. Original TODO entries were removed after these checks.

## 0.11.0 pipe visuals and clear-controlled routes

Software previews of the actual supplied textures verify the rounded hub corners
and curated autumn trees/fences, normal tree/shells, star posts/gear, varied
crystals, Bob-ombs/blasters and single speech bubble. This is not a Dolphin render.
Geometry regressions check walk/jump/PIPE order, rim/portal/sprite alignment,
marker clearance, reciprocal entrances, free shared hub topology and map caching.
Route tests cover independent 1-2 fork arms, cross-map airship naming, no overlap
with secret gates/free blue connectors, and preservation of old high item bits.
Emitted PAL2 tests compare all generated junction predicates against an independent
evaluator for empty, full, single-item and deterministic mixed masks. Existing
native hook and legacy-path suites also run. A Dolphin playtest is still needed
for the final in-game layering and pipe movement.

Final build 82a59f3e5b7be1305d2a206f5dd240cd: all 24 variant binaries compiled.
167 Python tests passed (4 playable-output tests deselected; 11,659 subtests).
126,705 emitted PAL2 cases passed: 118,932 grouped-route predicates/connectors,
4,607 general hooks, 2,460 legacy path cases, 670 trap cases and 36 regressions.
No playable seed/seed patch was generated and no running installation was changed.

## 0.10.3 shuffled airship post-clear crash

Read-only inspection mapped the reported PC 0x80e198f8 in build
fb3e7dd8867ae6dc903999003d0e138e to startMovementTo reading path->isAvailable
through a null pointer. The post-clear endLevels table still used the original
airship/fortress course ID and direction on shuffled map slots. Both native
auto-walk entry points now defer to AP gameplay, and startMovementTo rejects null
paths. Native regressions execute null and locked path calls without changing
movement state. The updated payload requires Prepare Seed and a Dolphin restart;
the existing seed remains compatible. Recovery has not been playtested in Dolphin.

## 0.10.2 Dolphin reconnect

Read-only inspection confirmed a live, matching native mailbox while the old client
kept reporting an unreadable MEM1 header after launching Dolphin. The reader now
unhooks stale mappings and clears cached session/ability synchronization state on
memory read errors. Regression tests cover header and mailbox failures followed
by automatic recovery without memory writes, plus the local `/rehook` command.
The native game payload is unchanged; live recovery with the updated client still
needs user verification after restarting that client.

## 0.10.1 consolidated progression choice

92 targeted Python tests passed (one playable output test deselected, 8,080
subtests). Coverage includes all three choice flags, route-item pool inclusion,
tower behavior, World A starting access and legacy explicit path-lock flags.
Options Creator displays Progressive, Progressive + Path Locks, Open in that
order and has no separate path-lock toggle. YAML uses progressive_path_locks.
Native code/build remains `fb3e7dd8867ae6dc903999003d0e138e`; the settings encoder
selects existing native flags. No new seed or playable patch was generated.


## 0.10.0 reported gameplay regressions

Native build `fb3e7dd8867ae6dc903999003d0e138e`: all 24 variant binaries compiled.
Python: 154 passed, four playable output-generation tests intentionally deselected,
11,657 subtests. Emitted PAL2 suites: 4,607 existing cases, 670 trap cases,
2,460 regular-path cases and 34 new regression cases (7,771 total). New tests
exercise save queuing/rollback restoration, disconnected-island reachability,
bamboo/cannon entry gates, map/death/clear trap lifetimes, final camera-matrix
translation and circular fully opaque darkness. Engine/graphics calls use doubles.
Independent duration words, the fourteen-stop hub order, reciprocal portals,
foreground destination layers and nonempty conditional world landmarks pass the
Python checks. Map generator version 6 invalidates old prepared layouts. A static
software preview of the hub was inspected from the player's supplied resources;
it is not a Dolphin render. Dolphin was not running for a live playtest, so actual
camera/render behavior and complete course returns still require confirmation.
No playable seed/patch was generated, installed APWorld replaced or game restarted.


## 0.9.0 all-path locks

Native build `a4958a5a0009611052d3c14258fd30a8` compiled all 24 variant binaries.
The new route catalogue has 282 items/765 segments, with no overlapping special
gates or shared hub routes. Python: 151 passed, four output-generation tests deselected, 11,657 subtests.
Regression coverage includes default-off and
on generation, Open-mode precedence, A-E starting access, in-memory seed metadata
validation/size and v4 mask read/write with v3 fallback. No playable patch is
created by those tests. Emitted PAL2 tests: 4,607 existing cases, 670 trap cases,
and 2,460 regular-path cases. The latter verify every regular route stays closed
without its item despite clear facts/Open mode, then opens with its own item.
Extra mask words trigger the existing visual refresh. These are engine-double
tests, not a complete Dolphin playthrough. Reachability logic remains absent.
No seed was generated, installed client replaced or running game restarted.


## 0.8.0 filler and traps

Build `caa7a4adbdc1abab00e3dafb2e551746`: all 24 variant binaries compiled.
Python: 133 passed, four output-generation tests deselected, 8,888 subtests.
Existing emitted PAL2 suite: 4,575 cases. New trap suite: 670 cases plus 3,600
active duration ticks, including all forms, delayed/repeated receipts, Extra Hit
hook ABI, native ice damage kind, fractional countdown/Time Up preservation,
pauses, resets, scroll bounds, native camera priority, edge deaths and darkness
mesh submission. Test commands: tools/test_native_hooks.py and
tools/test_trap_hooks.py. Engine and graphics calls use explicit doubles; these
checks do not establish actual rendering or a full Dolphin playthrough. No
playable seed or seed patch was generated and no running application was replaced.
New frequency options use the existing low/medium/high weights and total trap
percentage. Existing seeds retain their old item pools.


## 0.7.2 switch-palace shuffle

All four switch palaces and their physical map slots now participate in the
130-course pool. Python: 124 passed, four output-generation tests deselected,
7,965 subtests. Emitted PAL2 hooks: 4,575 cases using engine doubles, including
ordinary-slot/palace swaps, rewritten map conditions and original palace clear
checks. Existing generic origin restoration also handles palace returns; an
actual shuffled-palace playthrough in Dolphin remains unverified. Native code
and build ID remain `ea2c9595250aae7a6e743a700f78bfa2`; this change expands the
seed's mapping pool. Existing seeds retain their old mappings. No playable seed
or seed patch was generated.


## 0.7.1 goal catalogue correction

Native build: `ea2c9595250aae7a6e743a700f78bfa2`. Python suites: 123 passed,
four output-generation tests deselected, 7,965 subtests passed. Emitted PAL2
PowerPC hooks: 4,559 cases passed with explicit engine doubles. No new seed or
seed patch was generated. Regression assertions exclude Pipeline Tower's false
secret/pole checks and restrict tower/castle/airship poles to the three playable
exceptions. New seeds use 17 secret exits, 105 normal pole tips and 17 secret
pole tips; legacy location lists remain readable for existing seeds.


## 0.7.0 validation

Native build: `5390126fe1b2084031829606ccebdad1`.

Python regression suites: 122 passed, four output-generation tests intentionally
deselected, including 8,220 subtests. Emitted PAL2 PowerPC hooks: 4,591 cases
passed with explicit engine doubles. Tests cover gravity, checkpoint growth,
secret exits/poles, world access, regular/secret paths and extended map graphs.
All fourteen hub stops connect through shared routes; new pipes have reciprocal
links and gated access. Generated maps use the player's own clean resources.
The extended hub's rendering, camera and transition animations still require a
Dolphin playtest. These checks do not establish reachability logic or a complete
playthrough. No playable seed or seed patch was generated for this release.

All 24 binaries compile; 3,367 compiled PAL2 cases pass. New cases cover all 256
power-up ownership subsets and seeded rolls, actual filler inventory fallback
with save/ack/deduplication, each single-unlock active receipt, progressive fire/
ice/propeller/penguin/hammer drops across native Small/Super/Mini/Propeller states,
and immediate restoration of normal block/damage behavior when Mushroom is enabled.
Damage hooks only the native damage downgrade call. Progressive block wrappers
preserve the original selector and alter only a Small player's owned target form.
The RoulettePrize hook's source address was also corrected from a PAL2 address
to PAL1 0x80A9ACF0, mapping to the observed PAL2 routine entry 0x80A9AD10.
Build: 3fad2397019aa8a12c21f4849568ec32. Full Dolphin verification remains pending.

## Previous validation: 0.6.2

The original checks only covered ordinary crouch entry and one slide query.
Read-only inspection confirmed native base/Mario Crouch and Slip state IDs, the
ground-pound landing's alternate Crouch argument, and checkSlip at PAL 0x8004B1C0.
The combined build integrates its filter into Newer's existing MarioStateChanger
and preserves the original state manager. Locked transitions select native Walk
with argument zero; denied slides also clear horizontal slide momentum.
All 24 binaries compile; 1,191 PAL2 cases pass, including the actual combined
state-change wrapper, both base/derived states, independent crouch/slide rights,
landing arguments, velocity, replay bypass and the additional slide-entry hook.
Build: 7abe249c51dcb90125ad359e50a60d2d. Full Dolphin behavior remains unverified.
No seed/player patch generated and no live game code or installation modified.

## Previous validation: 0.6.1

Live rights updates previously called unlockPaths without finalisePathUnlocks,
leaving newly opened paths hidden at alpha zero. The update now waits for an idle
path manager, clears completed isNew flags, recomputes rights, replaces changed
course marker models after releasing the old model, and starts the native reveal.
All 24 binaries compile; 1,126 compiled PAL2 cases pass. New cases cover deferred
updates, release/rebuild/fade order, unchanged markers and rights, local removal,
high-word rights and stale isNew flags from earlier reveals. Build:
2a005bfb0799d1dd714de447149195a8. Tests use explicit scene/model doubles, not a
full Dolphin playtest. No new seed/player patch or live installation was changed.

## Previous validation: 0.6.0

Eight roulette instances are extracted from original Newer course sprite 176,
mapped by the supplied vanilla actor table to EN_RULETBLOCK (505), spawn offset
(+8,-16). The native roulette prize routine at PAL revision 2 0x80A9AD10 was inspected
read-only in the running game; an after-original hook preserves its normal prize.
Checks match the original course/area and nearest known block position.
All 24 binaries compile; 1,121 PAL2 cases pass, including each real catalogue
position, disabled flag, wrong profile/area, replay rejection, deduplication and
the actual post-original trampoline with ABI preservation. 85 targeted Python
tests and 6,923 subtests pass, including filtering old seeds, native settings bit,
offline journal recovery and shuffle hint destinations. Build:
fdb9c061e868a18ba670a001873a8496. A full Dolphin check roundtrip remains pending.
No playable seed/player patch was generated; the live game was only read.

## Previous validation: 0.5.4

The compiled spin gate resolves the carried actor using the native ID field and
requires profile AC_PROP_BLOCK (413) plus Pickup before bypassing Mario's spin/
power-up gates. Native checks cover ground/air, four current power-ups, missing
Pickup, another carried actor, stale IDs and no carried actor. All 24 binaries
compile; 1,073 compiled PAL2 cases pass (22e5514a2c50cc643af7c20abbd677e5).
19 client/DeathLink/installer tests and seven subtests pass, covering the patch-only
server address, live-game trigger, once-per-session behavior, manual disconnect
and preservation of an existing connection. No playable seed/patch generated.
In-game verification of the new propeller-box exception is pending.

## Previous validation: 0.5.3

Original WSEL path 72 is an isolated visual-control edge whose tile layer spans
the shared route, originally conditioned on Palm Beach clear. AP now keeps this
layer visible independently of world rights. The 40 world-specific branch paths
remain item-gated. All 24 binaries compile; 1,054 PAL2 cases pass, including the
base tile-layer alpha at 255 with zero world rights and every pipe branch closed.
Build: 8c2d57f23303effc6cbdca9db3247b9a. In-game verification is pending.

## Previous validation: 0.5.2

The original WSEL map has five-path conditional approaches per world; earlier
AP rules only overrode two pipe-adjacent paths, leaving the visible stop/approach
under vanilla conditions. Metadata now assigns each complete branch to its existing
World Access bit. All 24 native binaries compile (56ebab77730cdc2aa64ba9e3f82a4aee).
1,052 compiled PAL2 cases pass, including each of eight individual world rights
against all 40 hub paths and clearing all rights again. 53 targeted Python tests
and 5,066 subtests pass. Live Dolphin playtesting of the corrected hub is pending.
No seed/player patch generated; no live installation or process changed.

## Previous validation: 0.5.1

Live read-only diagnosis confirmed mailbox error 5, courseMapReady=false and a
valid APLVL001 buffer with logical size 856 versus loader transfer size 864.
The corrected code accepts the exact or DVD-aligned length, retaining header and
permutation checks. All 24 native binaries compile; 729 PAL2 cases pass, including
the actual initializer with both valid lengths and truncated/oversized buffers,
bad magic, incorrect logical length and duplicate course IDs. Targeted shuffle
and installer tests: 26 tests, 2,600 subtests pass. No seed/patch was generated.
The updated code has not yet been boot-tested in Dolphin; the live instance and
installed APWorld were left untouched.

## Previous validation: 0.5.0

All 24 native binaries compile (build 802ee176885bc070ea25ede618b9d710).
722 compiled PAL2 PowerPC cases pass, including the actual goal-score trampoline,
flagpole rejection cases/deduplication, course-node and normal/secret unlock-bytecode
permutation, and all eight worlds' blue-pipe routes with assigned-course clears.
90 targeted Python tests and 6,866 subtests pass. Coverage includes 127-course
permutations/fixed exclusions, hint destinations, the 856-byte mapping resource,
107 optional flagpole locations, and a real supplied-resource music overlay which
keeps all 21 finite native stream references unchanged.
No seed/player patch was generated and no running installation was modified.
Full Dolphin playtesting of shuffled bosses/returns and the new flagpole feature
remains outstanding; there is still no reachability logic.

---

## Previous validation: 0.4.2

All 24 native binaries compile; 648 compiled PAL2 PowerPC checks pass. The new
cases exercise the seed starting-node availability decision and the real native
isUnlocked method, including closed incoming paths, unrelated nodes/maps,
out-of-range indices, wrong save slot, absent settings and missing node tables.
The ordinary path-based fallback still works and no completion flags are forged.
63 targeted Python tests and 3,731 subtests pass. No new seed/seed patch was
created; no running Dolphin/client installation was changed or playtested.

---

## Previous validation records

# Current validation: 0.4.1

63 targeted Python tests and 3,731 subtests pass. New cases verify standard Random
as the default, removed fixed-lock options, optional mushroom default off, mandatory
power-up/path/world items, plain names with stable IDs, ring-option dependency,
and independent normal/hurry permutations. A supplied-resource music overlay check
passed with 109 mappings and matching channel counts; 40 of 42 custom pairs had
unrelated target themes in that deterministic verification permutation.

Native code is unchanged from 0.4.0 (636 compiled PAL2 checks recorded below).
No new seed or seed patch was generated and no Dolphin playtest was run.

---

## Previous validation records

# Current validation: 0.4.0

61 targeted Python tests and 3,731 subtests pass (seed output tests excluded).
All 24 native binaries compile and 636 compiled PAL2 PowerPC checks pass with
explicit engine test doubles. New checks cover option grouping/removal, standard
random starting worlds, toggle baselines, per-trap relative weights, 20% inventory
filler, DeathLink tags, duplicate reception, pending/ack transport, map/transition
waiting, natural death reporting, journal restart deduplication, no linked-death
echo, native common-death hook and sequence-lock nesting.

No new seed or seed patch was generated and no Dolphin playtest was run.
DeathLink's game side is exercised through compiled hooks and explicit engine
test doubles; live cross-game multiplayer testing remains pending.

---

## Previous validation records

# Current validation: 0.3.4

51 targeted Python tests and 3,457 subtests pass (output/seed-patch tests excluded).
The combined module compiles all 24 binaries; 620 compiled PAL2 PowerPC checks
pass with explicit engine test doubles. New cases cover the actual emitted
pause-exit instruction, final-Bowser Outro integration, wrong-course/replay
rejection, native clear persistence, all 60 shop purchases, duplicate debit
rejection and restored sold-out history. Client tests require a native journal
fact plus server confirmation for goal, with no unlock collection requirement.
Entrance locks are combined and trap percentages are checked at 0, 37 and 100.
No new seed or seed patch was generated, and no new Dolphin playtest was run.

## Previous option validation: 0.3.3

29 targeted option/gameplay tests and 2,676 subtests pass. All 32 combinations of
the four independent lock toggles and the old group toggles are checked against
item pool, goal requirements and the native baseline settings. Checkpoint sanity
is checked independently in both directions. The compiled game module is unchanged.
No new seed archive or seed-patch artifact was generated for this update.

Seed generation, hosting and seed-patch creation are user-managed. Do not run
Generate.py or create new playable seed/patch artifacts as routine verification;
prefer option tests in memory. Package only the APWorld unless explicitly asked otherwise.

## Previous complete validation: 0.3.2

The expansion has 95 passing Python tests and 2,148 subtests covering selected
movements, sanity filters, all 14 start descriptors, world portal gates, music
permutation integrity, generation, packaging, persistence and transport.
The 24 native binaries compile; 306 PAL2 PowerPC checks pass with explicit engine
test doubles. This is not a full Dolphin playtest of the new expansion.

The new checks include native pickup save requests/retries/deduplication, absence
of fabricated clear flags, shallow/submerged water cases, forced lava damage,
independent power-up/movement pools and the optional thirty-ring set.
Inventory checks cover all eight native slots, receipts on map/in levels,
duplicate acknowledgement, capacity, native save requests, locked stock-use
rejection and unchanged Mario forms. Python checks cover filler weights and
classification, inbox delivery and absence of implicit power-up unlocks.
The 0.3.0 upgrade test retains the seed directory, journal and native save while
replacing the code/config. These are automated engine doubles, not Dolphin playtests.

See [expansion.md](expansion.md) for behavior and seed compatibility.

## Commands

```powershell
$env:AP_TEST_WORLDS = 'newer_smbwii'
.venv/Scripts/python.exe -m pytest worlds/newer_smbwii/test -q --disable-warnings
.venv/Scripts/python.exe worlds/newer_smbwii/tools/build_game_patch.py
.venv/Scripts/python.exe worlds/newer_smbwii/tools/test_native_hooks.py
.venv/Scripts/python.exe worlds/newer_smbwii/build_apworld.py
```

---

## Historical validation records

# Current validation: 0.2.0

- 70 Python tests and 738 subtests pass, including gameplay generation, distinct
  location IDs, event bitset validation, offline checks, absolute unlock commits,
  client restart and durable monotonic unlock reconstruction.
- 210 compiled PAL2 PowerPC cases pass in Unicorn: all eight power-up kinds across
  all eight existing forms, stock rejection, movement gates, distinct spins,
  jump tiers, actual ring-start/eighth-coin hooks, switch profile variants,
  palace colour/cache flags and catalogue-filtered native-save observations.
- All 24 Newer/AP binaries compile. Other disc variants are not playtest-verified.
- Full Dolphin gameplay validation for 0.2.0 is still pending. PPC tests use engine
  test doubles and do not prove complete physics/actor-lifecycle behaviour.

```powershell
$env:AP_TEST_WORLDS = 'newer_smbwii'
.venv/Scripts/python.exe -m pytest worlds/newer_smbwii/test -q --disable-warnings
.venv/Scripts/python.exe worlds/newer_smbwii/tools/build_game_patch.py
.venv/Scripts/python.exe worlds/newer_smbwii/tools/test_native_hooks.py
.venv/Scripts/python.exe worlds/newer_smbwii/build_apworld.py
```

See [gameplay testing](gameplay_testing.md) for the manual test sequence.

---

# Historical transport validation

The table below records the earlier 0.1.x build, not the new gameplay hooks.

# Validation record — 0.1.0 prototype

| Check | Result | Evidence |
| --- | --- | --- |
| World, client, container, installer, mailbox and journal unit tests | Passed | 53 tests plus 46 subtests; includes observed normal-course flag regression and hosted server-address prefill |
| Webhost patch download for an unregistered custom game | Passed | Actual download function returns HTTP 200, correct file suffix and server metadata without a Newer entry in the host patch registry |
| Combined Newer/AP compilation | Passed | 24 binaries; C++ mailbox size/inbox-offset assertions; `local/combined-build.log` |
| Pristine upstream source unchanged | Passed | Tracked upstream diff empty |
| Real supplied Newer ZIP import/install | Passed | 586 MB local ZIP imported; all 1,026 resource fingerprints verified; `local/installation-smoke.log` |
| Cache reuse / seed and save path isolation | Passed | Installer tests, including no original writes and cached import after deleting source ZIP |
| Normal client setup GUI | Passed | Kivy window built, setup tab selected/rendered; `local/client-setup.png` |
| Installed frozen AP launcher/client | Passed | Archipelago 0.6.8 / Python 3.13 loaded the package, found the client entry and prepared the cached seed; `local/frozen-client-smoke.log` |
| Actual Options Creator YAML export | Passed | Newer selected in the source GUI, exported through its normal export function (dialog destination supplied by test); `local/options-creator-yaml/NewerGui.yaml` |
| Installed frozen generator | Passed | Generated the packaged gameplay world using Archipelago 0.6.8; `local/frozen-generation.log` |
| Actual AP server + gameplay client + simulated mailbox | Passed | Three checks, three Extra Life items, acknowledgements and journal cursor; restart did not reapply; `local/game-server-smoke-result.json` |
| Actual Dolphin descriptor boot | Passed for supplied extracted PAL copy | Dolphin 2606a stayed running, SMNP01 was readable and AP signature found in guest RAM; `local/dolphin-boot-result.json` |
| Real native map mailbox binding | Not manually tested | Boot signature is not proof of configured map heartbeat |
| Real Star Coin → server → native Extra Life | Not manually tested | Follow setup.md; automated roundtrip uses a model |
| Native save/reload and other regions | Not manually tested | No invented results |

From repository root:

```powershell
$env:AP_TEST_WORLDS = 'newer_smbwii'
.venv/Scripts/python.exe -m pytest worlds/newer_smbwii/test -q --disable-warnings
.venv/Scripts/python.exe worlds/newer_smbwii/tools/build_game_patch.py
.venv/Scripts/python.exe Generate.py --player_files_path worlds/newer_smbwii/examples --outputpath worlds/newer_smbwii/local/starcoin-generated --seed 24680
.venv/Scripts/python.exe -m worlds.newer_smbwii.tools.smoke_server worlds/newer_smbwii/local/starcoin-generated/AP_99839687692885328572.zip
.venv/Scripts/python.exe worlds/newer_smbwii/build_apworld.py
```

The server smoke tool really starts MultiServer and uses CommonClient. In Star
Coins mode only the mailbox/game side is simulated. It does not execute the C++
item application. The separate Dolphin boot test used a fresh local emulator
user directory, Null video backend and read-only DME observation, then stopped
only its own child process. No user save or original resource was changed.

Remaining manual matrix: first/new save slot 1; map binding; Palm Beach clear
with each coin; failed attempts; item arrival during a level/menu/transition;
map extra-life effect; save and native reload; client/game restart; wrong seed,
slot or ordinary Newer; ambiguous pending delivery; unsupported savestate rollback.
Repeat per region before claiming gameplay support. GUI/file dialogs and Options
Creator should also be checked manually in the installed frozen AP distribution.

The existing environment's optional `_speedups` sandbox-cache warning falls back
to Python LocationStore; its Python-version warning is unrelated to the native
Newer patch. Neither prevented the successful tests above.
