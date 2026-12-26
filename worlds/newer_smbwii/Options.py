"""Player-facing gameplay options."""
from dataclasses import dataclass
from Options import PerGameCommonOptions, Range, Choice, DefaultOnToggle, Toggle, DeathLink as BaseDeathLink

class DeathLink(BaseDeathLink):
    display_name = "Death Link"

class FlagpoleTipSanity(DefaultOnToggle):
    """Separate normal/secret flagpole checks: touch the tip and earn the native 1-Up."""
    display_name = "Flagpole Tip Sanity"

class RouletteBlockSanity(DefaultOnToggle):
    """One check for using each roulette block and releasing its prize."""
    display_name = "Roulette Block Sanity"

class LevelShuffle(DefaultOnToggle):
    """Shuffle all regular courses including towers/bosses and switch palaces. Houses, shops, Yoshi House, World 8 Bowser's Castle and the Bowser's Keep finale stay fixed."""
    display_name = "Level Shuffle"

class LockMovements(DefaultOnToggle):
    """Require AP unlocks for Mario and Yoshi movements. Off starts all movements unlocked."""
    display_name = "Lock Movements"

class LockInteractables(DefaultOnToggle):
    """Require unlocks for switches, palaces, red rings and Bone Coasters. Checkpoints and entrances have their own toggles."""
    display_name = "Lock Interactables"

class LockSuperMushroom(Toggle):
    """Include Super Mushroom in the locked power-up pool. Off starts normal mushrooms enabled.
    All seven special power-ups always require their matching items."""
    display_name = "Include Super Mushroom"

class LockCheckpoints(DefaultOnToggle):
    """Require Checkpoints to activate checkpoints. Independent of Checkpoint Sanity."""
    display_name = "Lock Checkpoints"

class EntranceLocks(DefaultOnToggle):
    """Require Doors, Pipes, horizontal Screen Transitions and Hidden Walls. Off starts all four unlocked."""
    display_name = "Lock Entrances"

class RedRingSanity(DefaultOnToggle):
    """Check normal red-ring challenges, excluding Dragonride Firesea's thirty-ring set."""
    display_name = "Red Ring Sanity"

class ChallengeRedRingSanity(Toggle):
    """Include Dragonride Firesea's thirty red-ring checks, only while Red Ring Sanity is enabled."""
    display_name = "Dragonride Firesea Red Rings"

class CheckpointSanity(DefaultOnToggle):
    """Touching each distinct checkpoint sends a location check."""
    display_name = "Checkpoint Sanity"

class ShopSanity(DefaultOnToggle):
    """Six one-time AP purchases per shop, paid with AP Star Coin items."""
    display_name = "Shop Sanity"

class YoshiHousePipeSanity(DefaultOnToggle):
    """One check for entering each coloured pipe in Yoshi House; each needs its matching Switch Palace."""
    display_name = "Yoshi House Pipe Sanity"

class ChallengeHouseSanity(DefaultOnToggle):
    """Complete each mini-star house by collecting every star in one successful run."""
    display_name = "Challenge House Sanity"

class MusicHouseSanity(DefaultOnToggle):
    """Complete each music house by playing all four songs correctly in one run."""
    display_name = "Music House Sanity"

class MusicShuffle(DefaultOnToggle):
    """Shuffle compatible looping music. Normal and hurry tracks shuffle independently.
    Finite tracks (including death, level clear and intro) stay unchanged."""
    display_name = "Music Shuffle"

class StartingWorld(Choice):
    """Starting world. Standard random selects among all fourteen. World-access logic is included; individual check requirements are not yet modeled."""
    display_name = "Starting World"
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
    default = "random"

class WorldProgression(Choice):
    """Progressive keeps normal clear-based progression, with progressive world
    items granting access first and the main-world tower routes afterwards. Path Unlock Items makes
    route items alone reveal and enable their paths, without completing the
    source level. Open World opens regular routes with World Access; secret-exit
    paths keep their items. Local blue-pipe exits stay free in every mode."""
    display_name = "World Progression"
    option_progressive = 0
    option_path_unlock_items = 2
    option_open_world = 1  # Preserve numeric values in existing seed patches.
    alias_progressive_path_locks = 2
    alias_open = 1
    default = 0

    @classmethod
    def get_option_name(cls, value):
        return {0: "Progressive", 2: "Path Unlock Items", 1: "Open World"}[value]

class TrapPercentage(Range):
    """Percentage of ordinary filler replaced by traps. Progression and AP shop currency are preserved."""
    display_name = "Trap Percentage"
    range_start = 0
    range_end = 100
    default = 10

class TrapFrequency(Choice):
    """Relative selection weight within the trap pool: low=1, medium=2, high=4. Trap Percentage controls the total."""
    option_low = 1
    option_medium = 2
    option_high = 4
    default = 2

class TimeAttackTrapFrequency(TrapFrequency):
    """Relative frequency of Time Attack Traps within the trap pool.
    This trap sets the level timer to 100."""
    display_name = "Time Attack Trap Frequency"

class InverseControlsTrapFrequency(TrapFrequency):
    """Relative frequency of Inverse Controls Traps within the trap pool.
    This trap inverts the players movement controls."""
    display_name = "Inverse Controls Trap Frequency"

class ShortTrapFrequency(TrapFrequency):
    """Relative frequency of Short Traps within the trap pool.
    This trap removes the current Power-Up."""
    display_name = "Short Trap Frequency"

class IceblockTrapFrequency(TrapFrequency):
    """Relative frequency of damage-free native ice imprisonment."""
    display_name = "Iceblock Trap Frequency"

class FastTimerTrapFrequency(TrapFrequency):
    """Relative frequency of a 4x level timer until Time Up or a level clear."""
    display_name = "Fast Timer Trap Frequency"

class DarknessTrapFrequency(TrapFrequency):
    """Relative frequency of reduced visibility for the configured Darkness Duration."""
    display_name = "Darkness Trap Frequency"

class EarthquakeTrapFrequency(TrapFrequency):
    """Relative frequency of screen shakes for the configured Earthquake Duration."""
    display_name = "Earthquake Trap Frequency"

class AutoscrollerTrapFrequency(TrapFrequency):
    """Relative frequency of forced scrolling for the configured Autoscroller Duration.
    Uses the current zone orientation and yields to cinematic camera locks."""
    display_name = "Autoscroller Trap Frequency"
    default = 1

class InverseControlsDuration(Range):
    """Inverse-control duration in active level seconds. Pauses on the map; ends on a level clear."""
    display_name = "Inverse Controls Duration"
    range_start = 5
    range_end = 300
    default = 30

class DarknessDuration(Range):
    """Darkness duration in active level seconds. Pauses on the map; ends on a level clear."""
    display_name = "Darkness Duration"
    range_start = 5
    range_end = 600
    default = 60

class EarthquakeDuration(InverseControlsDuration):
    """Earthquake duration in active level seconds. Pauses on the map; ends on a level clear."""
    display_name = "Earthquake Duration"
    default = 20

class AutoscrollerDuration(DarknessDuration):
    """Autoscroller duration in active level seconds. Pauses on the map; ends on a level clear."""
    display_name = "Autoscroller Duration"
    default = 180

@dataclass
class NewerSMBWOptions(PerGameCommonOptions):
    lock_movements: LockMovements
    lock_interactables: LockInteractables
    lock_super_mushroom: LockSuperMushroom
    lock_checkpoints: LockCheckpoints
    entrance_locks: EntranceLocks
    red_ring_sanity: RedRingSanity
    challenge_red_ring_sanity: ChallengeRedRingSanity
    checkpoint_sanity: CheckpointSanity
    yoshi_house_pipe_sanity: YoshiHousePipeSanity
    challenge_house_sanity: ChallengeHouseSanity
    music_house_sanity: MusicHouseSanity
    shop_sanity: ShopSanity
    flagpole_tip_sanity: FlagpoleTipSanity
    roulette_block_sanity: RouletteBlockSanity
    level_shuffle: LevelShuffle
    music_shuffle: MusicShuffle
    death_link: DeathLink
    starting_world: StartingWorld
    world_progression: WorldProgression
    trap_percentage: TrapPercentage
    time_attack_trap_frequency: TimeAttackTrapFrequency
    inverse_controls_trap_frequency: InverseControlsTrapFrequency
    short_trap_frequency: ShortTrapFrequency
    iceblock_trap_frequency: IceblockTrapFrequency
    fast_timer_trap_frequency: FastTimerTrapFrequency
    darkness_trap_frequency: DarknessTrapFrequency
    earthquake_trap_frequency: EarthquakeTrapFrequency
    autoscroller_trap_frequency: AutoscrollerTrapFrequency
    inverse_controls_duration: InverseControlsDuration
    darkness_duration: DarknessDuration
    earthquake_duration: EarthquakeDuration
    autoscroller_duration: AutoscrollerDuration
