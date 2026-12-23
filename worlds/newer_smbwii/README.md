# Newer Super Mario Bros. Wii - Archipelago 0.11.0

Experimental Newer v1.30 integration with an AP launcher client, cached game/mod
preparation, immediate Star Coin checks and autosaving, power-up/movement locks,
checkpoint/red-ring/shop checks, path/world items, music shuffle, traps, inventory
filler and Death Link. Includes level shuffle, Flagpole Tip Sanity and Roulette
Block Sanity. The gameplay goal is final Bowser in World 8's Bowser's Keep. Version 0.7.0 adds
a fourteen-world pipe hub, open-world progression, Space Low Gravity and separate
secret-exit/pole checks; new seeds are needed to include these features.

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

Reachability logic is not implemented. Current automated coverage includes Python
and compiled PAL2 hooks with engine doubles; it does not establish a complete
Dolphin playtest. Seed generation/hosting is user-managed. Development finishes
source files and the APWorld without automatically making playable seeds/patches.
