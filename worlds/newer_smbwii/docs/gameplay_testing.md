# Gameplay unlock test (0.2.0)

This is a hook test, without reachability logic. Random placements can lock
themselves. Use a test partner, starting inventory, or the server's item cheats
when enabled. Goal is receiving all 36 unlocks, not completing the story.

## Start

1. Close the Newer client before replacing its APWorld. Install the new package
   and restart the AP launcher. In Options Creator choose **Test Mode: Gameplay**.
   An example is `examples/NewerSMBW_Gameplay.yaml`.
2. Generate and host a **new** seed. Select its `.apnewersmbw` in Newer Setup,
   reuse the cached original game/Newer resources, and prepare the seed.
3. Save/exit the old Dolphin session normally. Launch the newly prepared seed
   through the client. Load native save slot 1 and visit the world map once;
   this binds the seed configuration. Start a level and connect to the room.
   Do not load a savestate from a different build/seed.

The 0.1.x seed and its save remain separate. Its three Extra Life items cannot
unlock any of the new abilities. Receiving an unlock never spawns its power-up:
it permits the next matching pickup. It remains unlocked after dying or losing
the form. Already received unlocks are restored from the AP history/journal.

## Power-ups

Start small. Collect each locked power-up: Mario must retain his current form,
and the pickup must take the game's normal duplicate sound/points/delete path.
The star must not start invincibility. Check while mounted on Yoshi as well.
Then receive the matching item and collect another pickup; it should behave
normally. Locked stock-menu choices must not change the player's form.

Items: **Super Mushroom Unlock**, **Fire Flower Unlock**, **Ice Flower Unlock**,
**Penguin Suit Unlock**, **Propeller Mushroom Unlock**, **Mini Mushroom Unlock**,
**Super Star Unlock**, **Hammer Suit Unlock**.

For example, when the host permits item cheats, enter `!getitem Fire Flower Unlock`
in the AP client. Otherwise have a test partner send the item normally.

## Movement and Yoshi

Test locked, receive the named unlock while staying inside the level, then repeat:

| Unlock | Expected scope |
| --- | --- |
| Run | Run input, preserving normal walking/jumping |
| Double Jump / Triple Jump | Native consecutive ground-jump tiers; not additional midair jumps |
| Ground Spin / Midair Spin | Separate grounded/airborne spins; propeller uses its own power-up unlock |
| Crouch / Slope Slide | Separate crouch and downhill-slide abilities |
| Ground Pound | Hip-attack input |
| Vine Climb / Vine Swing | Ordinary climb entry and Tarzan-rope entry separately |
| Wall Jump | Native wall-jump entry |
| Grab | Ordinary carry initiation (e.g. shells), preserving held-item controls |
| Pickup | Spin lift initiation (e.g. propeller boxes/frozen enemies/light blocks) |
| Swim | Swimming jump/stroke input; land jumping remains available |
| Yoshi | Mounting |
| Yoshi Flutter | Flutter trigger; normal Yoshi jump remains available |
| Yoshi Tongue | Eating action |

Every item name ends with ` Unlock`, e.g. `Yoshi Flutter Unlock`.

## Interactions and checks

**P-Switch**, **!-Switch**, **?-Switch**, **Doors**, **Pipes**, **Checkpoints** and
**Red Rings** have separate unlocks. Test normal and block-switch variants;
test both a pipe entrance and a scripted pipe exit, ordinary/ghost/castle doors,
and dying after a checkpoint. These actor variations still need Dolphin testing.

**Red/Blue/Yellow/Green Switch Palace Unlock** controls the corresponding coloured
Newer blocks independently of native palace completion. A palace clear is still
its own level-clear check. Existing blocks/cache update from the AP unlock mask.

- Star Coin: check immediately on the real native collection setter, in every
  catalogue level. Dying must not resend or erase the AP check.
- Red Ring: touching the ring or timing out must send nothing. The eighth coin
  sends the check for that specific ring/area. Repeat after dying and test a
  level containing multiple rings.
- Level Clear / Secret Exit: independent checks, from matching native saved
  completion flags on map return. A normal exit must not check the secret exit.
- Shops: six distinct purchase-slot checks per shop. Failed/insufficient-money
  purchases send nothing. Rebuying a slot does not create another AP location;
  normal shop costs/rewards are currently retained.
- Challenge House: the final required challenge star sends the completion
  check; entering, leaving or failing the house must not send it.
- World map: from a fresh file, walk to the blue warp hub before clearing the
  first level or reaching world 2. Only hub connectors are forced available;
  ordinary native secret paths are unchanged. Path unlock items come later.

Disconnect/reconnect and restart the client/game after testing. Checks must
remain checked and unlocks must be restored without granting extra lives again.
An ambiguous interrupted consumable still uses the existing `/discard_pending`
recovery; never delete its journal to replay lives.

## What is verified

Generation/transport tests and compiled PAL2 PowerPC tests pass. They do not
replace a complete Dolphin playtest of collision, animation, physics, area
transitions or every actor variant. Other regions compile but remain unverified.
