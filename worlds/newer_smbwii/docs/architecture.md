# Architecture

The independent World follows the user's existing module conventions. It has a
default Star Coins transport-test mode and an optional manual diagnostic mode.
Palm Beach has three actual game-derived locations, each backed by a verified
worldSlot/levelSlot/coin identity. There is no gameplay progression logic.

The standard launcher exposes the game to Options Creator and registers the
Newer client and `.apnewersmbw` file handler. Its seed-only container contains
public slot settings and binding identities, never item placements or resources.
CommonContext handles authentication, reconnect, received items, checks and goal.

The client embeds a Newer Setup tab in the normal AP GUI. ZIP import validates
the supported v1.30 assets into a shared cache, and the installer generates a
seed-specific Riivolution XML, external save redirect and Dolphin descriptor.
The original game is referenced; original mod resources are never patched.

`tools/build_game_patch.py` copies the pinned pristine Newer source to an ignored
build workspace, adds the original AP module and one source-level map execution
call after Newer's readiness check. It builds all eight variants using upstream's
address-porting/build machinery. The distributed code bundle contains only those
compiled MIT-licensed outputs and the required Newer license.

The native module publishes its own dynamically linked mailbox, loads the seed
config, reads confirmed Star Coins and applies Extra Life on the normal map.
The Dolphin transport discovers and validates that mailbox and writes only its
client-owned inbox. A durable intent/ack journal prevents blind consumable replay.

The first unmodified build passed before AP code was added. The baseline outputs
are not byte-identical to all supplied v1.30 code files; compatibility therefore
remains experimental despite successful PAL boot and signature loading. The
complete native pickup/item/save test is outstanding.

No NSMBW AP or Sonic source/hooks were copied. Those projects informed API,
module, identity, release-boundary and recovery design. Their initial source
survey and declared-option inventory remain research records, not parity claims.
