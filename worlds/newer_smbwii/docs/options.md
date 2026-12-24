# Options (0.12.4)

Options Creator uses these categories. Optional movement/interactable/entrance/checkpoint locks default to on.
Super Mushroom, DeathLink and the thirty-ring option default to off. New generation is always gameplay;
Test Mode, Diagnostic Checks and power-up/movement selection lists are removed.

## Locks

- lock_movements: lock Mario/Yoshi movement abilities and Space Low Gravity.
- lock_interactables: lock switches, switch palaces, normal red rings and Bone Coasters.
- lock_super_mushroom: optionally include the normal mushroom (default off).
- lock_checkpoints: independently lock checkpoint activation.
- entrance_locks: lock Doors, Pipes, horizontal Screen Transitions and Hidden Walls together, using separate items. Hidden Walls restores passage through solid concealing foreground tiles.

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

world_progression is one choice with three mutually exclusive modes:

- progressive (default): normal progression, with the existing secret/tower/world items.
- path_unlock_items (**Path Unlock Items**): require only the corresponding
  AP item for each complete clear-controlled route, without a source clear. The 128 items cover 580
  normal-clear-controlled segments; a normal clear alone cannot open its route.
  Initially available segments do not get items. Fork arms have separate items,
  while shared approaches open with either arm; native junction AND/OR rules
  refer to the route items. Cross-map connections are included.
- open_world (**Open World**): regular routes open with the corresponding World Access item, including
  tower routes. Secret-exit paths retain their required items.

The separate lock_all_paths YAML option has been removed. Older seed patches
keep their original segment-item mapping. Shared hub walking and local paths
from each world's first level to its blue pipe stay free in all modes, including
legacy seeds. The hub's world entrance branches still require World Access.
Route names refer to physical map slots independently of Level Shuffle, e.g.
`3-Airship to 4-1 Path`. Secret names include the full course label, e.g.
`1-8 Switch Shift Grove - Secret Exit Path`. Generation verifies enough locations are
enabled for required items/shop currency. Reachability logic remains absent.
All fourteen worlds have Access items and blue hub pipes. World 7 enters at 7-4.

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
currency. inverse_controls_duration controls active-level seconds (5-600).

Iceblock freezes Mario through the native damage-free ice state. Fast Timer
runs the countdown at 4x until native Time Up or a level clear; ordinary deaths
and manual exits do not cancel it. Darkness, Earthquake, Autoscroller and Inverse
Controls have their own active-level durations (5-600 seconds):

- inverse_controls_duration: default 30.
- darkness_duration: default 60.
- earthquake_duration: default 20.
- autoscroller_duration: default 180.

Remaining duration pauses on the map and during native pause/demo states, carries
into the next course, and ends on any level clear. Repeated receipts refresh the
affected timer. These timers are session state, not persistent across restarting
Dolphin. Time Attack is an immediate timer change; Iceblock retains its native
break/escape lifecycle rather than using an AP map-persistent timer.
Autoscroller moves right in wide zones or up in tall zones through the native
camera target input; its other axis follows Mario. Backgrounds, projection and
loading/culling retain the ordinary native pipeline. Speed increases throughout
the active attempt and resets after death/exit; remaining duration survives that
reset. Authored autoscrollers, cinematic camera locks and rooms too small to
scroll suspend the trap and its countdown. Native rails are never overwritten.
Fast Timer never stacks into 16x speed.

Inventory Power-up is a single filler name (20% of ordinary filler weight).
Each receipt adds one seeded random item to one of the eight stock slots. It
does not grant that power-up's ability; stock usage still needs the unlock.
The old named inventory IDs remain understood for existing seeds, but are no
longer chosen for new filler pools.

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

World Progression canonical YAML values are `progressive` (0),
`path_unlock_items` (2) and `open_world` (1). Old `progressive_path_locks` and
`open` spellings remain aliases. Path Unlock Items needs only the matching AP
route items, never a source clear. Cleared levels do not bypass missing items.
Paths reveal live when the map is idle; moving Mario defers refresh until safe.
