# Gameplay expansion 0.11.0

New seeds use path_layout=2 (APSettings flag 8192). The native clear predicates
are compiled into bounded prefix expressions over complete route-item bits.
Single-course forks split into independent destination items with shared OR
approaches; compound native AND/OR junction predicates are preserved. Only normal
clear-controlled edges are replaced. Secret/tower base-item IDs remain stable.
The 282 old regular-item bits and their original native table remain readable for
old seeds without exposing obsolete names in new generation. Local blue-pipe
connectors override either route table; world access is enforced at hub entrances.

Map patch version 7 uses native rounded hub bends and explicit v1.30 doodad
references for A-E and 9. Props never include separate shadows. Destination
links leave 72 pixels clear around the original level marker, then use a native
108-pixel jump to the pipe rim and a 60-pixel vertical PIPE segment. Sprite
placement is relative to the rim, not the hidden map-change node. Node exit slots
mirror native pipe geometry even when two geometric segments point downward.
The map cache includes both landmark selections and hub order in its signature.

0.10.1 replaces the separate path-lock YAML toggle with one World Progression
choice: progressive, progressive_path_locks, or open. Numeric Open=1 is retained
for old patches; Progressive + Path Locks uses 2. New patches still include the
computed internal lock flag so existing transport/native code remains compatible.
No native game-code or item-ID change is needed for this UI/option consolidation.


## Save, camera and map corrections (0.10.0)

Normal, quick and automatic Save prompts request a full asynchronous native save
and return to the map without confirmation/completion dialogs. Unrelated quit
confirmations remain. Course/secret clear facts queue saves as soon as observed,
and successful course returns also request a save. Previously observed native
coin/normal/secret facts are reapplied before path conditions are evaluated if
Game Over rolls the native block back. This does not manufacture unobserved checks.

Level markers now use the component actually reachable from Mario's current map
point, not just the presence of any available adjacent path. Thus disconnected
World 9 islands stay locked. Models are refreshed after initial path setup as well
as after received rights. An isolated saved cursor from the old hub layout is
moved to a nearby free shared stop. Bamboo/pole grab and pipe-cannon initialization
are gated before native state capture by Vine Climb and Pipes respectively.

The hub's top row is 1,A,2,B,3,4,C; traversing the bottom from right to left gives
5,D,6,E,7,8,9. Blue pipes remain visible, while their approach strips and themed
landmarks use their World Access rights. New names retain the native "To ..."
style. A/C destination pipes sit left of the starting course, B/D right, E above,
and World 9 below, each with a straight link. Imported paths/pipes draw in front
of destination terrain. Connected graph references, layer placement and static
software previews are verified; no Dolphin screenshot/playthrough is claimed.

Darkness uses a denser circular mask with fully opaque black outside its feathered
edge and late translucent draw priority. Autoscroll now updates the final camera
matrix and viewport bounds as well as Newer's intermediate camera position; native
rail structures are left untouched. Native autoscroll flags alone no longer
silently suppress the trap. Timed durations pause on maps, survive ordinary
deaths/manual exits, and end on a course clear. Fast Timer is 4x and remains until
Time Up or a clear. See options.md for the four independent duration options.


## Optional regular route locks

World Progression defaults to Progressive. Progressive + Path Locks adds one item per contiguous normal route
between map endpoints/junctions, including routes to houses, shops and ordinary
map transitions. The 282 items cover 765 original segments across the thirteen
course maps. Already gated secret-exit/tower/world segments retain their existing
rights. The shared pipe-hub walking network remains free, and generated hub-pipe
approaches still use their World Access items.

Regular item gates are applied after native clear conditions, Open progression
and blue-pipe convenience reveals. Thus clearing 6-1 does not open its route to
6-2 without `6-1 Bonechill Shaft to 6-2 Pumpkin Road - Path`. Receiving the item
opens all segments of that route; normal idle-time reveal refresh handles the
visual update without changing maps. Progressive + Path Locks retains the required tower items, while Open grants
regular/tower routes with World Access. These modes are now mutually exclusive. The physical route identity stays stable with
Level Shuffle; a route item does not depend on which course occupies the slot.

Existing path item IDs and the first 41 mask bits remain unchanged. Normal route
items use 0x4E560000 onward. New masks use append-only event extension version 4;
the client also accepts legacy version 3 for seeds without this setting. Both
client and prepared game code must be updated for the expanded masks. Creating a
new seed is required to include the new option/items; existing seeds retain
their previous progression. Starting-world access now uses its actual item bit
for A-E as well, rather than assuming every world occupies its numeric bit.


Current 0.7.1 behavior: the goal is Bowser's Keep. All 17 catalogue-declared secret exits have
checks, with separate normal/secret pole-tip checks. Unused goal actors do not
create additional checks. Pipeline Tower and Delusion Castle have no pole-tip
checks; only Factory Tower, Bowser's Castle and Clockwork Tower are exceptions
among tower/castle/airship courses. Location names use the
displayed course identifier and omit area suffixes. Checkpoints never grant
Super Mario. Space Low Gravity is a movement item and updates during play.
World Progression selects progressive or open regular routes, preserving secret
path locks. All fourteen worlds have Access items and reciprocal blue hub pipes;
World 7's pipe connects to 7-4. Shared hub routes remain visible without access.
New seeds are required to include these new items, settings and locations.
Music excludes non-looping tracks plus event/cutscene cues, including the looping
last-boss harp cue; this is filtering, not confirmation of the unidentified song.

Generate a new seed to change YAML options or include the new inventory filler.
Released 0.3.0, 0.3.1 and 0.3.2 seeds can also be
re-prepared with this client to apply the pickup/save and swim fixes while keeping
their seed/save identity; the optional thirty rings remain disabled in those seeds.
Seeds older than 0.3.0 use an incompatible location schema. The installed client and running
Dolphin session are not replaced by building this package.

## Options

See [options.md](options.md) for all 0.10.0 toggles, categories and YAML keys.
The gameplay mode is now fixed, selection lists are removed, and standard
Archipelago random is the default starting-world selection. Power-up/path/world
locks are fixed on; the normal mushroom is optional and defaults to free. Trap types have independent
low/medium/high weights. Music Shuffle and DeathLink are in Miscellaneous.

There is no reachability logic yet. Selected ability/path items may be placed behind
themselves, especially with random starting worlds. Use a controlled test multiworld
or local ability overrides; this is not yet a guaranteed completable randomizer.

## Receipts

`1-Up` retains the old Extra Life item ID. `Coins` adds a seeded random amount from
1–99 to the current counter, with normal 100-coin life rollover. `Random Power-up`
is about 1% of non-trap filler. It chooses only currently enabled power-ups,
including Star. If none are enabled, it adds one seeded random inventory power-up
instead, requests a native save and leaves Mario's current form unchanged. Stored
items still require their matching unlock to use.

While Super Mushroom is locked, damage that would downgrade a special form to
Super Mario instead downgrades directly to Small Mario. Progressive fire/ice/
propeller/penguin/hammer items can spawn their unlocked form directly for Small
Mario. Only the intended item's own unlock enables this bypass. Unlocking Super
Mushroom immediately restores native mushroom-first progressive drops and the
normal damage downgrade. With Include Super Mushroom off, mushrooms are enabled
from the beginning and the native progression applies throughout.

`Time Attack Trap` sets the current level timer to 100. `Inverse Controls Trap`
swaps left/right and up/down. `Short Trap` removes the current form and Star.
All three wait for a playable level when received on the map. Busy native form
changes are retried until accepted; committed receipts are not applied twice.

### Extra Hit and additional traps (0.8.0)

Extra Hit adds one protection charge (up to 99). The next ordinary damaging hit
uses that charge and sets the native 127-frame damage immunity/blink timer,
without changing Mario's form or losing a life. Small and Mini Mario are covered.
Pits, lava, poison, crushing and linked deaths retain their normal behavior.
Charges persist between courses in the running session, but not across a game
restart; receipts are still acknowledged once, so reconnecting does not duplicate
protection. There is no new stock-menu item or persistent native save field.

Iceblock Trap uses the native IceDamage state with DAMAGE_10 (16), which freezes
Small Mario too without a power downgrade. It retries during incompatible player
states rather than spending the receipt without applying it. Native ice break/
escape and subsequent invulnerability remain intact. Environmental hazards can
still harm the player during/after the freeze as in the original game.

Fast Timer Trap mirrors fractional native countdown for 4x speed until Time Up
or a level clear. Pause, scripted time changes, clock pickups and native hurry/Time Up handling
remain native. It leaves the final positive fraction for the original timer to
emit Time Up; setting the counter to zero directly would suppress that event.

Darkness Trap draws a soft spotlight around Mario for 60 active level seconds,
using a vertex-colour mesh rather than additional native darkness assets.
Earthquake Trap uses the native screen-shake effect periodically for a configurable
number of active level seconds (default 30). No falling rocks or terrain changes are spawned.

Autoscroller Trap uses Newer's camera-position override plus final view-matrix
application for a configurable duration (default 180 active level seconds). The current zone's aspect ratio selects horizontal
rightward or vertical upward movement at 0.5 world units per frame. The camera
stays within zone bounds. Falling behind its left/bottom edge uses native death.
Screen-sized rooms have no forced motion; external cinematic camera locks take
priority while native rail data remains intact. Zone changes rebind the camera to the new viewport.
The effect timer still runs in such rooms during active gameplay, so the trap
cannot wait indefinitely. It does not infer a complete route through each level.

All new receipts wait on the map. Darkness, earthquake and scrolling refresh on
repeat receipts; Fast Timer stays at 4x. Timed effects pause with the level timer
and on maps, and end on a clear. Camera ownership is released on exit/death.
They are transient effects, not persistent save fields. Automated native tests
cover the state transitions and mesh submission using engine doubles. Actual
rendering, camera interaction and course completion require a Dolphin playtest.

### Inventory filler

Eight rare items add one stored power-up to the world-map item menu:
Inventory Super Mushroom, Inventory Fire Flower, Inventory Propeller Mushroom,
Inventory Ice Flower, Inventory Penguin Suit, Inventory Mini Mushroom,
Inventory Star and Inventory Hammer Suit.

They account for 20% of non-trap filler in total (2.5% each). The remaining weights
are Coins 49%, 1-Up 25%, Extra Hit 5% and Random Power-up 1%. These are sampling weights;
individual seeds may contain different counts or none of a particular rare item.

Inventory receipts can arrive on the map or in a level. They add to Newer's native
stock, update the map menu counts and request a native autosave. The normal stock
cap is 99 per type; a receipt at the cap is acknowledged without exceeding it.
Stored power-ups do not transform Mario and do not grant any unlock. They can be
stored while locked, but using them requires their matching power-up unlock
(Inventory Star requires Super Star). The existing stock-use gate preserves
the stock and rejects the action while locked. Once unlocked, the normal Newer
menu applies and consumes the stored power-up. All seven special power-ups require their matching items; normal mushrooms use
`lock_super_mushroom`, which defaults off.

## Pause exit, goal and one-time shops

The normal pause-menu Exit Course option is enabled even for uncleared courses.
The native exit procedure and demo/transition safety checks remain intact. Leaving
a course does not manufacture its clear check; saved Star Coin pickups are retained.

The gameplay goal is defeating final Bowser in World 8's Bowser's Keep. The
combined module records its existing Level Clear check at the final boss's Outro
entry and requests a native save. The client sends goal completion only after that
native fact is in its journal and the bound server confirms the check. It requires
no full collection of ability or path unlocks. The generator uses a locked Victory
event at the castle; course reachability logic is still not implemented.

Every AP shop slot is purchasable once. Successful purchases mark the slot and
debit its full AP Star Coin price immediately. Further attempts play the invalid
action sound and do not spend currency. Known purchase history is restored before
AP purchasing is enabled, so reconnecting does not make bought slots purchasable.


## Verification scope

Python tests cover generation, protocol, installer, persistence and reconnect behavior.
The compiled PAL2 PowerPC hooks are exercised with explicit engine test doubles.
These checks do not replace a Dolphin playtest of the new features. Other disc
variants are compiled but have not received the same runtime coverage.

## Level shuffle (0.5.0)

All 130 eligible courses shuffle between map slots, including towers, castles, bosses
and all four switch palaces. Shops, Challenge/Toad houses, Yoshi's House and World 8 Bowser's Castle/Bowser's Keep
stay fixed. The seed contains a validated permutation; the installer writes its
APLevels.bin. Original course IDs remain unchanged in play, including their
entrances, Star Coins, checkpoints, rings, goal checks and secret exits.
The world-map HUD shows the physical slot number and assigned course name.
AP location names include original course numbers/names; the standard hint entrance
field identifies the destination slot. Returning from a course restores its physical
map/node and suppresses vanilla tower/cutscene relocation assumptions.

Clearing the first physical course in worlds 1-8 reveals that world's blue-pipe
connector, including when a different course occupies that slot. World Access also
opens those connectors; hub-side destination gates still require their items.
Each hub destination item controls its entire five-path approach, including the
visible stop point outside the pipe. Vanilla boss-clear requirements no longer
hide an AP-accessible world's hub label.
Received world/path rights refresh on the current map using the native reveal
animation. Movement and active map animations defer the update until idle.
Changed level-marker models are released and rebuilt with their new colour;
completed reveal flags are reset before subsequent updates. No map reload is needed.
World 7's pipe enters at 7-4 on StarrySky. Its local connector opens with
World 7 Access; the backward route toward 7-3 is not force-opened in progressive
mode. Open mode opens regular owned-world routes while preserving secret gates.

Flagpole Tip Sanity adds 105 normal and 17 secret locations, awarded by the native goal-score 1-Up
popup. Ordinary 1-Ups, lower pole scores and replay/demo runs do not count.
The HNS/hatena switch family (including the switch in 6-1) now uses the ?-Switch
item; !-Switch and P-Switch families remain independent.

Music shuffle excludes every native stream marked non-looping in its original
BRSTM header (21 streams), including death, course-clear and intro music. Custom
streams also require their actual looping flag. Only compatible channel formats
mix, and normal/hurry variants remain independent.

## Star Coin persistence and Swim

Crouch and Slope Slide also gate native Mario state transitions, including crouch
after a ground-pound landing and alternate slope entries. Denied transitions go
through the native standing/walking state so previous-state cleanup still runs.
Denied slides clear horizontal slide momentum. Normal permitted transitions and
ground-pound execution keep their native behavior.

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

## 0.4.1 changes

Normal and hurry streams now shuffle independently, within compatible channel
formats. Custom map streams still carry their matching ADPCM metadata. Inventory
and ability item IDs are unchanged, but their names no longer append Unlock.
The extra Dragonride Firesea ring locations require normal Red Ring Sanity too.
Fixed path/world-access/special-power-up locks apply to newly generated slots;
existing seeds retain the item placements and baselines stored in their slot data.
