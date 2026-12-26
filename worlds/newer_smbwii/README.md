# Newer Super Mario Bros. Wii - Archipelago 0.14.1

Experimental Newer v1.30 integration with an AP launcher client, cached game/mod
preparation, immediate Star Coin checks and autosaving, power-up/movement locks,
checkpoint/red-ring/shop checks, path/world items, music shuffle, traps, inventory
filler and Death Link. Includes level shuffle, Flagpole Tip Sanity and Roulette
Block Sanity. The gameplay goal is final Bowser in World 8's Bowser's Keep. Version 0.7.0 adds
a fourteen-world pipe hub, open-world progression, Space Low Gravity and separate
secret-exit/pole checks; new seeds are needed to include these features.

Version 0.14.1 imports the reviewed currency requirements for all nine real shops,
removes the unused World 9 shop from new seeds, and names progressive world items
`Progressive <World Name> Travel Pass`. The shop pool now contains 189 AP Star Coins
for 54 purchases. Existing item IDs and Fallmart purchase IDs stay unchanged.

Version 0.14.0 adds actual map/road reachability, self-lock protection for all map
keys, bonus-fortress path items, unnumbered singleton sanity names and removal of
Palm Beach's unused-room roulette check from new seeds. See [map progression](docs/map_progression.md).
The supplied [APStar assets were inspected](docs/apstar_assets.md); model changes remain deferred.

Version 0.13.0 adds progressive main-world items, Lakitu Cloud and Motion Control,
and the first 140 reviewed check rules from the logic sheet. The December TODO
fixes cover switches, pickup, Penguin sliding, goal-time traps, camera updates,
checkpoint music and safer hub refreshes. See [the complete change notes](docs/todo_2026_12.md).
Generate a new seed for the changed item pool; Prepare Seed applies code fixes
to compatible old seeds while retaining their saves and original item pools.

Version 0.12.10 automatically reconciles savestate loads without stopping checks.
Sent checks and local give/remove overrides stay durable; restored-away receipts
are replayed from the original AP history. Normal fresh boots retain the completed
delivery cursor. Local `/set small|mushroom|fire|ice|mini|propeller|penguin|hammer|star`
changes Mario's current form/star independently of unlocks and AP item history.
The dedicated command/ack uses appended event-mailbox fields, not player-memory
writes. States from native build 597136e9599dd7a9695b1bebf25324ec (0.12.8/0.12.9)
remain readable for check sync; `/set` requires states made with the new game code.
Update, Prepare Seed and restart Dolphin once for that code. No new seed needed.

Version 0.12.9 adds coarse world-access generation logic. Each check requires
the Travel Pass of its physical map world after Level Shuffle; shops and houses
stay fixed. A randomized placement order prevents world-access self-locks and
cycles even with minimal accessibility. In solo play the first new world pass
must be in the starting world. Multiworld can distribute passes remotely.
Individual paths, movements, power-ups and check requirements are not modeled,
so this does not establish full gameplay reachability. New generation is required
to use these rules; existing seeds are unchanged. No native-code rebuild needed.

Version 0.12.8 applies destination world/map music after all six added blue-pipe
arrivals. Music lookup uses the actual requested zone record during transitions;
zones sharing an authored theme within a course reuse one shuffled normal/hurry
assignment, including room returns. Open World preserves secret-side-branch
requirements on 29 derived outgoing/return road segments, including A-A, 6-A,
2-A and the 6-7/E-1 branch. Pyramid Castle's eighth event-spawned red coin can
identify its check without a retained ring actor. Dragonride Firesea ring labels
follow the authored event order 1..30 while pickup IDs remain unchanged.
World E uses its native faded ends and properly ordered blaster layers; its hub
Bob-omb is lowered. Update and Prepare Seed for existing-seed fixes; new generation
is needed only to see corrected ring labels in the server's location names.

Version 0.12.7 adds local give/remove bundles (powerups, movements, worlds,
paths, entrances, switches, interactables), world-named Travel Pass items,
independent Challenge/Music House Sanity and four Yoshi House pipe checks.
Houses remain available until a successful run. Yoshi House has its own
1-1 to 1-Yoshi Path item; coloured pipes require their matching Switch Palace.
Autoscroller uses a stable 1.0 horizontal / 0.5 vertical speed, holds its camera
during power-up animations, and pauses in Bowser's Keep's downward zone.
The secret branch around 6-7/6-8 and E-1 remains gated in Open World. Map revisions
use the actual yellow platforms in E, faded stubs, corrected scenery depth,
a raised C cloud/longer approach and a foreground A fence.
Update/Prepare Seed for existing-seed fixes; generate a new seed yourself for
the added checks, Yoshi House path item and new item labels.

Version 0.12.6 fixes Dragonride Firesea's 30 permanent event rings: native
successful contact sends each check, while ordinary challenges still require
all eight red coins. It also completes the notes/TODO map revisions, keeps first
marker ground independent of road locks, gates the two return routes by World
Access, and blocks Hidden Walls at their foreground edge without reveal effects.
Music Shuffle now assigns balanced, independent normal/hurry tracks per stage
zone, including separate boss arenas, while retaining the existing UI/map shuffle.
Update and Prepare Seed for an existing seed; no new generation is required.

Version 0.12.5 restores the native split blue-pipe artwork (full rear, cut-out
front) in the hub and added destinations. Worlds A/B use short mainland routes
with the requested trees removed; C uses a cloud landing and fixed connector
camera, D uses WCCPaths rock terrain, E uses a flat mountain and wooden bridge,
and 9 has no added ground. Hub E's right Bob-omb/blaster and C's gear are adjusted.
Routine game synchronization/waiting messages stay in the setup status only;
actual errors remain logged. Update and Prepare Seed; no new seed is needed.

Version 0.12.4 adds Hidden Walls to Entrance Locks (new seeds). Locked solid
concealing foreground tiles behave as ordinary solid terrain; owning the item
restores normal passage. Legacy seeds keep passage enabled. Added destination
pipes now reuse the native hub's jump-depth lift, followed by ordinary occluded
descent. Six circular pipe landings, flush level-marker connections, foreground
route props and a higher World 9 destination replace the previous capped strips.
Update and Prepare Seed for map/animation fixes on existing seeds.

Version 0.12.3 adds the requested Fullmap L123 C0/L97 C6 rocks above World E's
hub pipe. World Progression now offers Progressive, Path Unlock Items and Open
World. In Path Unlock Items mode, ownership alone opens and reveals each route;
source level clears are unnecessary and cannot bypass a missing item. Live
redraw combines shared graphics layers, so locked neighbors cannot hide grants.
Existing numeric modes and old YAML aliases remain compatible.

Version 0.12.2 gives Autoscroller a constant speed of 1.25 units/frame, below
Mario's native walking speed of 1.5. Screen Transitions now gates only horizontal
player/Yoshi wraps, leaving normal area changes such as Rooftop Hop's opening
usable. Climb and Swing replace the Vine-prefixed names with unchanged item IDs;
old command aliases remain accepted. Update and Prepare Seed for existing seeds.

Version 0.12.1 corrects the destination pipe layers: dirt stays on the terrain
plane behind Mario/level markers; pipes keep the foreground plane for descent.
Rounded landing strips join the level markers and support the pipe bottoms.
The jump starts before the pipe and ends at its rim. World 9's Newer wordmark
is aligned by its white artwork centre, and the A/C props receive small placement
adjustments. Map caches include the patch source fingerprint. Existing seeds and
the native payload remain unchanged; update and Prepare Seed to rebuild maps.

Version 0.12.0 adds Bone Coaster (Interactables) and Screen Transitions (Entrance
Locks), with legacy seeds leaving both usable. Inventory Power-up is one seeded
random stock receipt; old specific receipts remain supported. Autoscroller now
feeds native calcScroll instead of moving the render matrix, follows the player
on the other axis and waits in authored autoscrollers. See 0.12.2 for its speed.
Darkness uses circular rings with a wider smooth edge. Live world/path grants
reveal instantly without the hub's incompatible camera-pan sequence.
The bonus-world hub props sit lower and keep their original animation curves,
including the rotating gear and phased Parabeetle, with the Newer starburst logo
for World 9. New items require a new seed; fixes/visuals apply to older seeds
after updating and Prepare Seed. A Dolphin playtest is still required.

Version 0.11.0 rebuilds the pipe hub with rounded native corners and hand-picked
bonus-world landmarks, without separate shadow assets. The six added destination
pipes use walk/jump/vertical-pipe movement and leave the level marker unobstructed.
Progressive + Path Locks now uses 128 complete clear-controlled routes, including
cross-map routes such as `3-Airship to 4-1 Path`. Fork arms have separate items;
shared approaches and junction AND/OR rules are retained. Local routes to the
blue pipes are always free; hub entrances still use World Access.
New route grouping/names apply to newly generated seeds. Existing seeds retain
their original item-bit mapping; visual/pipe fixes apply after Prepare Seed.

Version 0.10.3 disables native fortress/airship post-clear auto-walking during AP
gameplay and rejects null movement paths. Native exit directions belong to the
original course rather than its shuffled map slot. Existing seeds remain valid;
update the APWorld and use Prepare Seed with Dolphin stopped to rebuild game code.

Version 0.10.2 releases stale Dolphin memory hooks after read failures and retries
automatically. `/rehook` also resets the reader without restarting Dolphin or the
AP connection. Updating this client requires no new seed or game preparation.

Version 0.10.1 combines progression into one choice: Progressive (default),
Progressive + Path Locks, or Open. The separate YAML path-lock toggle is removed;
existing seed patches retain their internal flag and remain compatible.

Version 0.10.0 queues normal/quick/automatic saves without save confirmation,
restores observed course facts after native rollback, and bases marker availability
on reachable routes. Bamboo and pipe-cannon entry now use their ability locks.
Fast Timer runs at 4x until Time Up or a clear; timed traps keep their remaining
active-play duration across map visits/deaths and have independent duration options.
Darkness has an opaque circular mask; autoscroll also applies the final view matrix.
The fourteen-pipe hub follows 1,A,2,B,3,4,C / 9,8,7,E,6,D,5 (bottom left-to-right),
with themed landmarks and straight visible return links. See validation notes:
static previews and native tests do not replace a Dolphin playtest.

Version 0.9.0 adds **Lock All Paths**, off by default. It adds 282 route items
covering 765 otherwise ungated map segments. Ordinary clears no longer open those
routes while enabled. Existing special-path/world items remain unchanged. The
shared hub walkway stays free. Update the APWorld and re-prepare the game code;
create a new seed to enable this option.

Version 0.8.0 adds Extra Hit filler and Iceblock, Fast Timer, Darkness, Earthquake
and Autoscroller traps, each with a frequency setting. Timed effects use active
level time. The camera and visibility effects still need a Dolphin playtest.

Version 0.7.2 adds all four switch palaces to level shuffle (130 courses),
including their map slots. A new seed is required to shuffle them.

Version 0.7.1 removes checks inferred from unused goal actors: Pipeline Tower
has no secret exit or pole-tip check. Secret exits follow LevelInfo (17 exits),
and boss-course poles are restricted to Factory Tower, Bowser's Castle and
Clockwork Tower. Existing seeds retain their location lists; generate a new seed
to use the corrected checks.

- [Setup](docs/setup.md)
- [YAML options and categories](docs/options.md)
- [Example YAML](examples/NewerSMBW_Gameplay.yaml)
- [Game behavior](docs/expansion.md)
- [Validation](docs/testing.md)

The APWorld includes the combined Newer/AP code and small metadata catalogues.
Players supply their own original game and clean Newer mod archive; original game
assets are not distributed. See docs/licenses.md for notices.

Only coarse world-access logic is implemented. Current automated coverage includes Python
and compiled PAL2 hooks with engine doubles; it does not establish a complete
Dolphin playtest. Seed generation/hosting is user-managed. Development finishes
source files and the APWorld without automatically making playable seeds/patches.
