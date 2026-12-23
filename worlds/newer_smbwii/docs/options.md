# Options (0.6.0)

Options Creator uses these categories. Optional movement/interactable/entrance/checkpoint locks default to on.
Super Mushroom, DeathLink and the thirty-ring option default to off. New generation is always gameplay;
Test Mode, Diagnostic Checks and power-up/movement selection lists are removed.

## Locks

- lock_movements: lock all seventeen Mario/Yoshi movement abilities.
- lock_interactables: lock switches, switch palaces and normal red-ring activation.
- lock_super_mushroom: optionally include the normal mushroom (default off).
- lock_checkpoints: independently lock checkpoint activation.
- entrance_locks: lock doors and pipes together, using their two unlock items.

Off starts the affected abilities enabled and removes their items from the pool.

The seven special power-ups, secret/post-tower paths and World Access items are
always locked; lock_powerups, path_unlocks and world_access are no longer YAML
options. Starting-world access is still precollected for numbered worlds 1-9.
Item names are plain names, e.g. Fire Flower, Run, Doors or Checkpoints, without
an Unlock suffix. Item IDs are unchanged.

## Sanities

- red_ring_sanity: normal red-ring challenges.
- challenge_red_ring_sanity: **Dragonride Firesea Red Rings**, included only if
  red_ring_sanity is also on.
- checkpoint_sanity: each distinct checkpoint touch.
- shop_sanity: six one-time AP purchases per shop, paid with AP Star Coins.
- flagpole_tip_sanity: one check per course for earning the native 1-Up at the
  top of its goal flagpole (107 courses, default on).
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

level_shuffle defaults to on. All 127 regular courses mix, including towers,
castles and bosses. Challenge/Toad houses, shops, Yoshi's House and World 8
Bowser's Castle stay fixed. Map slot numbers stay physical; names show the assigned
course. AP locations retain original course names/numbers and hints include the
destination map slot. There is no reachability logic yet.

## Traps

trap_percentage is the total percentage of ordinary filler replaced by traps (0-100).
Each of time_attack_trap_frequency, inverse_controls_trap_frequency and
short_trap_frequency accepts low, medium or high. These are relative weights
1, 2 and 4 within that fixed trap pool. They do not replace progression or shop
currency. inverse_controls_duration controls active-level seconds (5-120).

## Miscellaneous

music_shuffle permutes compatible looping streamed music. Finite death, course-clear,
intro and other jingles remain unchanged. Normal/hurry tracks shuffle independently.
death_link (displayed as **Death Link**) enables Archipelago
DeathLink in both directions. Incoming deaths wait on the map or during a native
transition; linked deaths are not rebroadcast. DeathLink is disabled by default.

The full gameplay goal is final Bowser in World 8. Reachability logic is not yet
implemented. See expansion.md for game behavior and setup.md for launcher setup.
