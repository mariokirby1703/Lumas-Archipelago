# Local unlock commands (0.2.1)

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
| `/give all` / `/remove all` | Enable/disable all 36 unlocks locally |
| `/unlocks` | List effective states and their source (AP/local give/local remove) |
| `/unlock_reset` | Clear all local overrides and restore AP-owned unlocks |

Names are case-insensitive, accept an optional ` Unlock` suffix, and support
underscores. Common aliases include `pilz`, `fire`, `ice`, `propeller`, `mini`,
`star`, `hammer`, `rennen`, `spinjump`, `flutter`, `tongue` and `checkpoint`.
Unknown or ambiguous names are rejected. Consumables such as Extra Life are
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
