"""Options for the minimal ingame transport test and the manual diagnostic."""
from dataclasses import dataclass

from Options import PerGameCommonOptions, Range, Choice, DefaultOnToggle, Toggle, OptionSet
from .Items import UNLOCKS


class TestMode(Choice):
    """Gameplay: experimental power-up, movement and interaction unlocks, with checks across Newer.
    No reachability logic: use a controlled test multiworld or starting inventory to avoid locked seeds.
    Crouch and Slope Slide are separate unlocks. Goal: defeat Bowser in World 8's final castle.
    Star Coins: three checks in Palm Beach. Native pickups are checked and autosaved immediately.
    Received 1-Up items are applied in levels or on the world map.
    Diagnostic: manual client checks without Dolphin.
    """
    display_name = "Test Mode"
    option_star_coins = 0
    option_diagnostic = 1
    option_gameplay = 2
    default = 2


class DiagnosticChecks(Range):
    """Number of manual client checks in the diagnostic seed. These are not game locations."""
    display_name = "Diagnostic Checks"
    range_start = 1
    range_end = 16
    default = 3


class MovementItems(OptionSet):
    """Movement abilities included as AP items. Unselected movements start enabled."""
    display_name = "Movement Items"
    valid_keys = frozenset(name.removesuffix(" Unlock") for name in list(UNLOCKS)[8:25])
    default = valid_keys


class PowerupItems(OptionSet):
    """The seven special power-ups included as AP unlock items; omitted ones start enabled.
    Super Mushroom uses its own Lock Super Mushroom option."""
    display_name = "Power-up Items"
    valid_keys = frozenset(name.removesuffix(" Unlock") for name in list(UNLOCKS)[1:8])
    default = valid_keys

    def __init__(self, value, *args, **kwargs):
        # Accept the previous eight-entry YAML list without displaying a second
        # Mushroom control in Options Creator. The separate toggle governs it.
        super().__init__(set(value) - {"Super Mushroom"}, *args, **kwargs)


class LockSuperMushroom(DefaultOnToggle):
    """Require Super Mushroom Unlock for normal mushrooms and their inventory items.
    Off starts mushrooms unlocked. Independent of Power-up Items and Randomize Power-ups."""
    display_name = "Lock Super Mushroom"


class LockCheckpoints(DefaultOnToggle):
    """Require Checkpoints Unlock to activate checkpoints. Off starts them unlocked.
    Independent of Checkpoint Sanity checks and Randomize Interactions."""
    display_name = "Lock Checkpoints"


class EntranceLocks(DefaultOnToggle):
    """Require Doors Unlock and Pipes Unlock to use level doors and pipes.
    Off starts both unlocked. Independent of Randomize Interactions and map path items."""
    display_name = "Entrance Locks (Doors and Pipes)"


class RandomizePowerups(DefaultOnToggle):
    """Master switch for the seven special Power-up Items. Super Mushroom has its own option."""
    display_name = "Randomize Power-ups"


class RandomizeInteractions(DefaultOnToggle):
    """Require unlocks for switches, switch palaces and red rings.
    Checkpoints, doors and pipes have their own independent lock options."""
    display_name = "Randomize Interactions"


class RedRingSanity(DefaultOnToggle):
    """Check completed normal red-ring challenges. The thirty-ring World 8 level has its own option."""
    display_name = "Red Ring Sanity"


class ChallengeRedRingSanity(Toggle):
    """Add all thirty red-ring challenges in the World 8 challenge level as locations.
    Independent of Red Ring Sanity; disabled by default."""
    display_name = "30-Ring Challenge Sanity"


class CheckpointSanity(DefaultOnToggle):
    """Touching each distinct checkpoint sends a location check."""
    display_name = "Checkpoint Sanity"


class ShopSanity(DefaultOnToggle):
    """Six AP purchases per shop, paid with AP Star Coin items rather than ingame pickups."""
    display_name = "Shop Sanity"


class MusicShuffle(DefaultOnToggle):
    """Shuffle Newer and native streamed music, including maps, menus, bosses and fanfares.
    Normal/hurry pairs and compatible channel formats are preserved. Sound effects are unchanged."""
    display_name = "Music Shuffle"


class PathUnlocks(DefaultOnToggle):
    """Secret-exit and post-tower paths require their own items instead of native clear conditions."""
    display_name = "Path Unlock Items"


class WorldAccess(DefaultOnToggle):
    """Gate both ends of World 1-8 blue pipes, plus the World 9 path at Yoshi's House.
    Bonus worlds A-E remain connected through their secret paths."""
    display_name = "World Access Items"


class StartingWorld(Choice):
    """Start at the first level of a chosen world or a random one among all 14.
    No reachability logic yet; random seeds can lock themselves."""
    display_name = "Starting World"
    option_random_world = 0
    option_world_1 = 1
    option_world_2 = 2
    option_world_3 = 3
    option_world_4 = 4
    option_world_5 = 5
    option_world_6 = 6
    option_world_7 = 7
    option_world_8 = 8
    option_world_9 = 9
    option_world_a = 10
    option_world_b = 11
    option_world_c = 12
    option_world_d = 13
    option_world_e = 14
    default = 0


class TrapPercentage(Range):
    """Trap share of the remaining filler slots, from 0 to 100 percent.
    0 disables traps; 100 replaces all ordinary filler with traps.
    Progression and AP shop currency are never replaced."""
    display_name = "Trap Percentage (%)"
    range_start = 0
    range_end = 100
    default = 10


class InverseControlsDuration(Range):
    """Inverse-controls duration in active level seconds; paused on the world map."""
    display_name = "Inverse Controls Duration"
    range_start = 5
    range_end = 120
    default = 30


@dataclass
class NewerSMBWOptions(PerGameCommonOptions):
    test_mode: TestMode
    diagnostic_checks: DiagnosticChecks
    powerup_items: PowerupItems
    movement_items: MovementItems
    randomize_powerups: RandomizePowerups
    lock_super_mushroom: LockSuperMushroom
    randomize_interactions: RandomizeInteractions
    lock_checkpoints: LockCheckpoints
    entrance_locks: EntranceLocks
    red_ring_sanity: RedRingSanity
    challenge_red_ring_sanity: ChallengeRedRingSanity
    checkpoint_sanity: CheckpointSanity
    shop_sanity: ShopSanity
    music_shuffle: MusicShuffle
    path_unlocks: PathUnlocks
    world_access: WorldAccess
    starting_world: StartingWorld
    trap_percentage: TrapPercentage
    inverse_controls_duration: InverseControlsDuration
