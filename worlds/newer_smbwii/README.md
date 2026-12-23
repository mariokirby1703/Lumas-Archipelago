# Newer Super Mario Bros. Wii - Archipelago 0.9.0

Experimental Newer v1.30 integration with an AP launcher client, cached game/mod
preparation, immediate Star Coin checks and autosaving, power-up/movement locks,
checkpoint/red-ring/shop checks, path/world items, music shuffle, traps, inventory
filler and Death Link. Includes level shuffle, Flagpole Tip Sanity and Roulette
Block Sanity. The gameplay goal is final Bowser in World 8's Bowser's Keep. Version 0.7.0 adds
a fourteen-world pipe hub, open-world progression, Space Low Gravity and separate
secret-exit/pole checks; new seeds are needed to include these features.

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
