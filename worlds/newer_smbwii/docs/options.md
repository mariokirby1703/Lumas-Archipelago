# Options (0.9.0)

Options Creator uses these categories. Optional movement/interactable/entrance/checkpoint locks default to on.
Super Mushroom, DeathLink and the thirty-ring option default to off. New generation is always gameplay;
Test Mode, Diagnostic Checks and power-up/movement selection lists are removed.

## Locks

- lock_movements: lock Mario/Yoshi movement abilities and Space Low Gravity.
- lock_interactables: lock switches, switch palaces and normal red-ring activation.
- lock_super_mushroom: optionally include the normal mushroom (default off).
- lock_checkpoints: independently lock checkpoint activation.
- entrance_locks: lock doors and pipes together, using their two unlock items.

Off starts the affected abilities enabled and removes their items from the pool.

The seven special power-ups, secret/post-tower paths and World Access items are
always locked; lock_powerups, path_unlocks and world_access are no longer YAML
options. Starting-world access is still precollected for all fourteen worlds, including A-E.
Item names are plain names, e.g. Fire Flower, Run, Doors or Checkpoints, without
an Unlock suffix. Item IDs are unchanged.

## Sanities

- red_ring_sanity: normal red-ring challenges.
- challenge_red_ring_sanity: **Dragonride Firesea Red Rings**, included only if
  red_ring_sanity is also on.
- checkpoint_sanity: each distinct checkpoint touch.
- shop_sanity: six one-time AP purchases per shop, paid with AP Star Coins.
- flagpole_tip_sanity: separate checks for earning the native 1-Up at normal and
  secret goal flagpoles (105 normal and 17 secret, default on).
- roulette_block_sanity: one check per roulette block when it releases its prize
  (eight blocks, default on). Merely seeing/spawning the block does not count.
  The native prize is preserved; using a block again does not add another check.

Sanity checks and ability locks remain independent. The extra thirty-ring set
requires both ring toggles; it cannot enable ring checks on its own.

## World

starting_world accepts world_1 through world_9 and world_a through world_e.
Use Options Creator's normal **random** selection or `starting_world: random`.
The standard Random toggle is selected by default (`StartingWorld.default = "random"`).
There is no custom random_world entry. Path and world-access item locks are always enabled.

world_progression accepts progressive (default) or open. Open makes regular
routes available with the corresponding World Access item and grants tower-path
rights; secret-exit paths still require their items. All fourteen worlds have their
own Access items and blue hub pipes. World 7 enters at 7-4; the backward route
toward 7-3 follows normal progression in progressive mode.

lock_all_paths is a toggle, default false (**Lock All Paths**, World category).
When enabled, every regular route between map points needs its own AP item:
282 items cover 765 connected original path segments. Completing a level alone
cannot open its next route. Existing secret-exit, tower and World Access gates
keep their current items; the same segment is never assigned two path items.
Shared walking in the pipe hub stays free. This option takes priority over
world_progression: open, including its normally free tower rights. Route names
refer to the physical map slots, independently of Level Shuffle. Unlabelled
junctions are distinguished by a nearby course and junction number.
As with the existing unlock pool, generation checks that enabled locations can
hold all required items and shop currency; very sparse sanity settings may need
more checks enabled. Reachability logic is still not implemented.

level_shuffle defaults to on. All 130 eligible courses mix, including towers,
castles, bosses and all four switch palaces. Challenge/Toad houses, shops, Yoshi's House and World 8
Bowser's Castle and Bowser's Keep finale stay fixed. Map slot numbers stay physical; names show the assigned
course. AP locations retain original course names/numbers and hints include the
destination map slot. There is no reachability logic yet.

## Traps

trap_percentage is the total percentage of ordinary filler replaced by traps (0-100).
Each of time_attack_trap_frequency, inverse_controls_trap_frequency,
short_trap_frequency, iceblock_trap_frequency, fast_timer_trap_frequency,
darkness_trap_frequency, earthquake_trap_frequency and autoscroller_trap_frequency
accepts low, medium or high. These are relative weights
1, 2 and 4 within that fixed trap pool. They do not replace progression or shop
currency. inverse_controls_duration controls active-level seconds (5-120).

Iceblock freezes Mario through the native damage-free ice state. Fast Timer
doubles the countdown until leaving the course. Darkness reduces visibility to
a soft spotlight for 60 active seconds; Earthquake shakes the screen for 30.
Autoscroller forces rightward scrolling in wide zones or upward scrolling in tall
zones for at most 180 active seconds, ending on course exit. It respects native
scrolling/camera locks and waits for a scrollable zone. Repeated timed traps
refresh their duration; Fast Timer does not stack into 4x speed.

Extra Hit is filler (5% of non-trap filler weight). It banks one normal hit,
replacing power loss/death with native damage invulnerability. Unused charges
carry between courses in the current game session, up to 99. These effects wait
for gameplay when received on the map. A fresh seed includes the new item pool.

## Miscellaneous

music_shuffle permutes compatible looping streamed music. Finite death, course-clear,
intro and other jingles remain unchanged. Normal/hurry tracks shuffle independently.
death_link (displayed as **Death Link**) enables Archipelago
DeathLink in both directions. Incoming deaths wait on the map or during a native
transition; linked deaths are not rebroadcast. DeathLink is disabled by default.

The full gameplay goal is final Bowser in World 8, Bowser's Keep. Reachability logic is not yet
implemented. See expansion.md for game behavior and setup.md for launcher setup.
