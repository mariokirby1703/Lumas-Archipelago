# Local commands (0.13.0)

Prepare a **Gameplay** seed in the Newer client. These commands work offline
and while inside a level. They change only the local effective unlock state;
they do not send fake items, location checks, or inventory changes to AP.

| Command | Effect |
| --- | --- |
| `/give Run` | Enable running locally |
| `/give Super Mushroom` or `/give pilz` | Permit normal mushroom pickups |
| `/give Yoshi Flutter` | Enable flutter; spaces and quotes are supported |
| `/remove Grab` | Block new ordinary grabs, including sleeping Koopa shells |
| `/remove Super Mushroom` | Block future mushroom transformations, even if AP owns the unlock |
| `/give powerups` / `/remove powerups` | All eight power-up rights |
| `/give movements` / `/remove movements` | Mario/Yoshi movements and Space Low Gravity |
| `/give worlds` / `/remove worlds` | All fourteen hub world-access rights |
| `/give paths` / `/remove paths` | All routes, including Yoshi House; world passes stay separate |
| `/give entrances`, `switches`, `interactables` | Enable each category; `/remove` supports the same names |
| `/give Yoshi's Island Travel Pass` | Grant a named world locally; old `World 1 Access` is also accepted |
| `/give all` / `/remove all` | All forty-two abilities and every world/route right locally |
| `/give cloud` / `/remove cloud` | Lakitu Cloud riding |
| `/give motion` / `/remove motion` | Native tilt controls for motion objects |
| `/give Progressive Koopa Planet Travel Pass` | All three local stages: access and both tower routes |
| `/unlocks` | List effective states and their source (AP/local give/local remove) |
| `/unlock_reset` | Clear all local overrides and restore AP-owned unlocks |
| `/set propeller` | Set Mario's current form to Propeller Mario |
| `/set mushroom` | Set Super Mario without changing mushroom ownership |
| `/set small` | Remove the current power-up and Star effect |

`/set` also accepts `fire`, `ice`, `mini`, `penguin`, `hammer` and `star`.
These are one-shot local changes, not unlock grants or synthetic AP items.
They work offline and wait for an active level and a ready player; pause/demo
states are not interrupted. The latest queued `/set` replaces an earlier one.
`/set star` grants a temporary native Star effect without changing Mario's form.
Use `/give` and `/remove` separately to control which abilities are permitted.

Prepare Seed and restart Dolphin once after upgrading to install the new command
handler. Create new savestates after this update for `/set`; restoring a state
containing the previous code cannot install the new handler. Compatible 0.12.8/
0.12.9 states still support check/unlock synchronization without a forced restart.

Names are case-insensitive, accept an optional ` Unlock` suffix, and support
underscores. Common aliases include `pilz`, `fire`, `ice`, `propeller`, `mini`,
`star`, `hammer`, `rennen`, `spinjump`, `flutter`, `tongue` and `checkpoint`.
Unknown or ambiguous names are rejected. Consumables such as 1-Up are
outside this command interface.

Overrides persist per seed/player in the existing client journal. AP item
reconnects cannot undo an explicit `/remove`; `/give` reverses that removal,
and `/unlock_reset` restores the real AP state. Giving everything locally does
not satisfy the server goal or add anything to the AP received-item history.

Removal controls future use/entry/pickups. It does not shrink an already powered
Mario, eject an existing Yoshi rider, or teleport an already held object away.
Normal release, damage and subsequent pickup rules still apply.

The native mailbox now accepts complete effective snapshots, including removal
of bits. Only the client-owned unlock request fields are written by Python.

## Code upgrade

0.2.1 explicitly accepts the 0.2.0 build `87287ee39519d30d0bc4472ee793cfc1`.
Its seed, server slot data, save directory and journal identity remain unchanged;
the installer selects the newer native code and config on the same descriptor.
Restart the client and Dolphin after preparing it. An old emulator savestate
cannot load the new code. Earlier 0.1.x seed builds are still incompatible.

New-save intro skipping uses Newer's normal save-and-world-map transition at
the opening entry point. It does not mark a level complete or modify credits
and other cutscenes. Grab now gates `dEn_c::carry_check`, which shell collision
actually calls; the existing-carrier query `PlayerCarryCheck` is left untouched.

Validation: 76 Python tests/738 subtests and 217 compiled PAL2 PowerPC cases pass.
The previous build's locked mushroom and AP-unlocked mushroom were confirmed
by the user in Dolphin. The new intro/grab behaviour has automated coverage;
no additional hands-on playtest is claimed.

Canonical item names no longer end in Unlock. Old suffixed names remain accepted as local command aliases.

World and route overrides persist in the journal and participate in the existing
live map refresh. `/unlock_reset` clears both ability and route/world overrides.
`/unlocks` lists abilities; `/status` remains available for connection diagnostics.
