# Initial implementation feature matrix

Historical 0.0.1 survey: the Newer column records the initial workspace state.
For current 0.1.0 functionality, see [prototype_status.md](prototype_status.md).

Reference: `Miiroun/Archipelago-NewSuperMarioBrosWii`, branch `NSMBW`, commit
`e5748ea267574174c5c39bfa556a1b8149435c8c`. Paths below are relative to its
`worlds/nsmbw/`. This is a source survey, **not a complete runtime audit**.
The exhaustive declared option inventory is [reference_options.md](reference_options.md).
No reference code/binaries are copied into this integration.

| Area | Actual source evidence inspected | Current Newer implementation / decision |
| --- | --- | --- |
| APWorld and slot data | `world.py::NSMBWworld`, `fill_slot_data`, create methods | Independent diagnostic World, same AP API |
| Items, progressives, filler, traps | `items.py`, `options.py`, client `handle_receive_items`, `handle_filler`, `handle_progressives` | Diagnostic Receipt only; no gameplay items |
| Locations | `locations.py`; client `check_level_completion`, `check_starcoins`, `check_special_levels` | Manual diagnostic namespace only |
| Regions/access | `regions.py`, `rules.py`, `raw_rules.py` | No gameplay access rules; use Koopatlas data later |
| Server auth/ReceivedItems | `NSMBW_client/NSMBWContext.py::on_package`, `handle_receive_items` | Real CommonContext connection, bound slot data |
| Checks/dedup | `send_location_with_id` subtracts previous sends, delegates to `check_locations` | Manual sends; server dedup verified locally |
| Goal | `send_goal`, `handle_check_goal_complete`; goal options bowser/starcoins/hintmovies/levels | Diagnostic goal only; real goals deferred |
| Dolphin transport | `dolphin_interface_client.py::connect`, pointer/address read/write and `verify_target_address` | No Dolphin writes until verified combined module |
| Memory symbols/regions | `memoryAddresses.py::SymbolReader`, `MemoryAddresses` | No copied offsets; dynamic Newer locator must be verified |
| Game code/loader | `NSMBW_client/riivolution_patch/`, `patcher.py::create_riivolution_xml` | Keep Newer's loader; do not combine two code loaders |
| Patching/assets | `patcher.py` has disc extraction, resource changes and Riivolution creation | Inventory/plan only; actual installer blocked |
| Save isolation | `create_riivolution_xml` emits external savegame; context has seed-name hash and patch/run flow | No native saves touched; durable AP save protocol still required |
| Seed identity | `on_package` hashes server seed; patcher uses slot/team/seed in installation name | Explicit seed/slot binding in diagnostic manifest/client |
| World unlocks | `WorldUnlock` separate/single/progressive/unlocked, `handle_unlocked_worlds` | Deferred; Newer world map differs |
| Level unlocks | `LevelUnlock` implements vanilla/all_unlocked; requires-item value is commented out | Do not assume reference has per-level item unlocks |
| Level shuffle | Options include boss locks, coin worlds, cannons, ambushes, plando/remove; world has shuffled order | Deferred until Newer data is verified |
| Movement/abilities | `RandomizeAbilities`, included abilities, received unlocks | Deferred, no Sonic logic copied |
| Power-ups | `RandomizePowerups`, progressives and client handling | Deferred; Newer Hammer Suit needs independent verification |
| Extra check categories | Options declare 1-ups, 99 coins, red rings, roulette, blocks, enemies, flagpole, ambush, Toad houses | Full declarations inventoried; each runtime path needs a separate audit |
| Hint/scouting | `send_random_hint`, `send_hints_hm` emit LocationScouts; Hint Movie shop options present | Deferred; no unnecessary placement disclosure |
| DeathLink | `handle_check_deathlink`, `send_group_death`, `update_death_link_group`, amnesty/grace options | Deferred until verified Newer death hooks |
| Cosmetic shuffles | `patcher.py` includes tile recoloring; YAML fields include music/background/palette/tile/enemies/entrances | Inventory is not proof every option works; no port yet |
| Starting world/exclusions | Option fields and `set_starting_world`, generation adjustment | Deferred |
| Tracker | `ut_can_gen_without_yaml`, regeneration passthrough, tracker folder and `ut_auto_tab` | Ordinary AP diagnostic regions only; no custom tracker claims |
| GUI/commands | `main_client.py`, `main.kv`, `NSMBWCommandProcessor.py` | CommonClient GUI/CLI registration; diagnostic `/status`, `/check` |
| Reconnect/recovery | Context package/state matching and client tests present | Actual server reconnect/history verified; no consumable replay claims |
| Reference tests | World `test/` and client `test_client/` present | New independent tests; upstream suite not executed |

Remaining research: trace every option to all generation, game code and client
effects; examine save serialization and journal behavior; execute upstream's
test suite in its own supported environment; validate region/revision handling;
review all third-party notices before any source reuse. Do not equate complete
declared-option inventory with full functional parity analysis.
