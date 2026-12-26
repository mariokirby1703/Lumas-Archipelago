# Map progression — 0.14.0

Generation now evaluates the actual 13 world maps and 944 road segments, including
native AND/OR junctions, inter-map portals, secret paths, blue-pipe exemptions,
and the selected progression mode. Check requirements follow the shuffled course;
map requirements follow its physical slot. Reviewed level-clear requirements also
apply when a normal road requires clearing that source slot. Unreviewed gameplay
requirements are still incomplete and are not represented as fully verified logic.
With Level Shuffle, the starting slot is swapped with another shuffled course if
its reviewed clear rule requires a locked ability. This prevents a known first-
course barrier from hiding every subsequent ability/key source. Unreviewed
courses still use the coarse assumption; full shuffle gameplay logic is pending.

In Progressive mode the main-world items grant access first, then the tower road.
World 8's third copy opens its second tower stage. Bowser's Keep explicitly needs
all three copies. A later copy can be placed behind earlier copies, but not behind
itself. Valid alternate routes through other worlds are included in reachability.

All three modes now include these separate cross-world road items:

- A-Fortress to 2-4 Path
- B-Fortress to 3-6 Path
- C-Tower to 7-2 Path
- D-Fortress to 6-3 Path

The existing item IDs are reused without shifting any saved transport bits.
The shared B-Fortress / 3-Tower junction preserves its OR condition. An unrelated
world's normal route is not required merely because the bonus route joins it.
New seed settings enable these native road overrides; old seeds retain their
original item pools and behaviour.

The normal multiworld fill checks item reachability for Newer players even under
Minimal Accessibility, instead of stopping once Bowser becomes beatable. This
includes abilities needed to clear intervening courses, and retains item sharing
with other games. The selected accessibility is restored in post-fill. Map-key
placements respect reviewed gameplay and shop-currency requirements. Explicit
per-item checks additionally reject placements requiring that very key or the
same/later progressive stage. Constrained map keys are filled before abilities;
the normal reverse-fill reachability checks then place those abilities around
the established map chain.

Checkpoint, Red Ring and Roulette Block names omit their number when the course
contains only one. Courses with multiple instances retain numbered names and all
location IDs stay stable. Sanity toggles handle both naming forms.

Palm Beach's roulette was extracted from area 4, zone 1, but that room has no
usable incoming entrance: its main-course link is marked exit-only. New seeds
exclude that location. Its old ID remains recognised for existing seed patches;
new Roulette Sanity seeds contain seven checks.

A new seed is necessary for the new placement logic, bonus-path pool and retired
roulette check. No playable seed or patch was generated as part of this update.

## Spoiler Paths

The spoiler's Paths section lists the AP region traversal, not the physical map
roads or required items. Our AP regions group checks by their physical world;
the detailed road graph and reviewed gameplay requirements run inside access
rules. Therefore a printed `Menu -> Newer -> World 1` does not mean every World 1
check is immediately available. Repeated names such as `Menu -> Menu -> Newer`
come from the automatically named AP entrance. Collection spheres describe the
order in which progression becomes reachable; Paths alone cannot show our rules.
