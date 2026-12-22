# Gameplay expansion 0.3.4

Generate a new seed to change YAML options or include the new inventory filler.
Released 0.3.0, 0.3.1 and 0.3.2 seeds can also be
re-prepared with this client to apply the pickup/save and swim fixes while keeping
their seed/save identity; the optional thirty rings remain disabled in those seeds.
Seeds older than 0.3.0 use an incompatible location schema. The installed client and running
Dolphin session are not replaced by building this package.

## Options

- `lock_super_mushroom`: independently require the normal mushroom unlock (default on).
  Off starts normal mushrooms and their inventory use unlocked, without adding the
  Super Mushroom Unlock item to the pool. Independent of both power-up options below.
- `powerup_items`: the seven special power-ups to randomize; omitted power-ups start enabled.
  Super Mushroom now has its own toggle. Previous YAML lists containing that entry
  are accepted, but `lock_super_mushroom` governs its lock.
- `movement_items`: the 17 movement abilities to randomize; omitted abilities start enabled.
  These selections have separate Power-ups and Movements groups in Options Creator.
- `randomize_powerups`: master toggle for the seven special power-ups, normally on.
- `lock_checkpoints`: independent checkpoint activation lock (default on).
- `entrance_locks`: one option for both doors and pipes (default on), replacing
  the former `lock_doors` and `lock_pipes` YAML keys. On includes the separate Doors
  Unlock and Pipes Unlock items; off starts both unlocked and omits both items.
  These options are independent of `randomize_interactions`. Pipe activation in
  levels is separate from world-map path/access items.
- `randomize_interactions`: switches, switch palaces and red rings only.
- `red_ring_sanity`: completed challenges, excluding all 30 rings in the World 8 challenge level.
- `challenge_red_ring_sanity`: the thirty World 8 rings as an independent optional
  set of checks, default off. It also works when normal `red_ring_sanity` is off.
- `checkpoint_sanity`: 130 distinct checkpoint touches, identified by course, area and position.
  Independent of `lock_checkpoints`: checks can be enabled with unlocked checkpoints,
  or disabled while retaining the activation unlock item.
- `shop_sanity`: 60 one-time purchases in ten shops. Prices are 1, 2, 2, 3, 5, 8;
  the pool contains 210 AP Star Coin items. Native Star Coin pickups send their own
  checks but do not pay these prices. Purchase history restores spent currency on reconnect.
- `music_shuffle`: seeded permutations of custom level/boss music, map music and
  native streamed music including menus and fanfares. Normal/hurry pairs and channel
  formats remain compatible; map ADPCM metadata follows its stream. Sequenced
  layers and sound effects are excluded. Audio stays in the user's disc/mod cache.
- `path_unlocks`: secret-exit and post-mid-tower paths use separate AP items.
- `world_access`: World 1–8 blue pipes are gated at both ends; World 9 Access opens
  the Yoshi's House route without the vanilla Star Coin or final-boss requirement.
  Worlds A–E use their secret paths and have no separate World Access items.
- `starting_world`: `random_world`, `world_1`…`world_9`, or `world_a`…`world_e`.
  A numbered starting world's Access item starts collected. All 14 starts are supported.
- `trap_percentage`: 0–100 percent of remaining filler slots replaced by traps
  (default 10). Available under Traps in Options Creator. Zero disables traps;
  100 replaces all ordinary filler, while preserving progression and shop currency.
- `inverse_controls_duration`: active level seconds (default 30; map time is paused).

There is no reachability logic yet. Selected ability/path items may be placed behind
themselves, especially with random starting worlds. Use a controlled test multiworld
or local ability overrides; this is not yet a guaranteed completable randomizer.

## Receipts

`1-Up` retains the old Extra Life item ID. `Coins` adds a seeded random amount from
1–99 to the current counter, with normal 100-coin life rollover. `Random Power-up`
is about 1% of non-trap filler; it grants a form or Star even without its unlock.

`Time Attack Trap` sets the current level timer to 100. `Inverse Controls Trap`
swaps left/right and up/down. `Short Trap` removes the current form and Star.
All three wait for a playable level when received on the map. Busy native form
changes are retried until accepted; committed receipts are not applied twice.

### Inventory filler

Eight rare items add one stored power-up to the world-map item menu:
Inventory Super Mushroom, Inventory Fire Flower, Inventory Propeller Mushroom,
Inventory Ice Flower, Inventory Penguin Suit, Inventory Mini Mushroom,
Inventory Star and Inventory Hammer Suit.

They account for 4% of non-trap filler in total (0.5% each). The remaining weights
are Coins 70%, 1-Up 25% and Random Power-up 1%. These are sampling weights;
individual seeds may contain different counts or none of a particular rare item.

## Pause exit, goal and one-time shops

The normal pause-menu Exit Course option is enabled even for uncleared courses.
The native exit procedure and demo/transition safety checks remain intact. Leaving
a course does not manufacture its clear check; saved Star Coin pickups are retained.

The gameplay goal is defeating final Bowser in World 8's Bowser's Castle. The
combined module records its existing Level Clear check at the final boss's Outro
entry and requests a native save. The client sends goal completion only after that
native fact is in its journal and the bound server confirms the check. It requires
no full collection of ability or path unlocks. The generator uses a locked Victory
event at the castle; course reachability logic is still not implemented.

Every AP shop slot is purchasable once. Successful purchases mark the slot and
debit its full AP Star Coin price immediately. Further attempts play the invalid
action sound and do not spend currency. Known purchase history is restored before
AP purchasing is enabled, so reconnecting does not make bought slots purchasable.

Inventory receipts can arrive on the map or in a level. They add to Newer's native
stock, update the map menu counts and request a native autosave. The normal stock
cap is 99 per type; a receipt at the cap is acknowledged without exceeding it.
Stored power-ups do not transform Mario and do not grant any unlock. They can be
stored while locked, but using them requires their matching power-up unlock
(Inventory Star uses Super Star Unlock). The existing stock-use gate preserves
the stock and rejects the action while locked. Once unlocked, the normal Newer
menu applies and consumes the stored power-up. A special power-up omitted from
`powerup_items` starts unlocked; normal mushrooms use `lock_super_mushroom`.

## Verification scope

Python tests cover generation, protocol, installer, persistence and reconnect behavior.
The compiled PAL2 PowerPC hooks are exercised with explicit engine test doubles.
These checks do not replace a Dolphin playtest of the new 0.3.0 features. Other disc
variants are compiled but have not received the same runtime coverage.

Level randomization is planned, not implemented in this version.

## Star Coin persistence and Swim

Each actual Star Coin pickup sets only its coin bit in the native save and starts
an asynchronous native save immediately. If a save is already running, a pending
request retries during game/map ticks. A second pickup during a write queues a
follow-up save. No level clear, exit or manual save is required. The client also
flushes each observed check to its journal before sending it to the server.
Allow the asynchronous write to finish before abruptly terminating Dolphin.

Swim no longer intercepts jump-button routines. Puddles and hip-deep water allow
normal native jumping. Without Swim, the native fully-submerged flag (head below
water) invokes forced lava damage, including when a Star is active. Unlocking Swim
restores normal underwater movement. Native demo/death safeguards still apply.
