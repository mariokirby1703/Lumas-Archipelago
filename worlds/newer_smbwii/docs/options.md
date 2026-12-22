# Options

The default is Gameplay mode. All current YAML options and item behavior are
listed in [the 0.3.4 expansion guide](expansion.md). Options Creator exposes these
through the normal Archipelago launcher. A complete hand-editable YAML is in
[NewerSMBW_Gameplay.yaml](../examples/NewerSMBW_Gameplay.yaml).

Star Coins mode retains the three-check Palm Beach transport test; Diagnostic
mode provides 1–16 manual `/check N` checks without Dolphin. Gameplay has no
reachability logic yet.

Game/ZIP paths, cache and auto-start are local client setup preferences, not YAML options.

`lock_super_mushroom`, `lock_checkpoints` and `entrance_locks` are
independent toggles (default true). False means always unlocked and no corresponding
unlock item in the pool. `entrance_locks` controls doors and pipes together;
remove the former `lock_doors` and `lock_pipes` YAML keys.
`checkpoint_sanity` controls checks, not activation locks.

`trap_percentage` accepts 0–100 and appears in the Traps group. It controls the
share of remaining filler, preserving progression items and AP shop currency.
The gameplay goal is always final Bowser in World 8, rather than collecting all unlocks.
