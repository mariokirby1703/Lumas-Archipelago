"""Options for the minimal ingame transport test and the manual diagnostic."""
from dataclasses import dataclass

from Options import PerGameCommonOptions, Range, Choice


class TestMode(Choice):
    """Gameplay: experimental power-up, movement and interaction unlocks, with checks across Newer.
    No reachability logic: use a controlled test multiworld or starting inventory to avoid locked seeds.
    Crouch and Slope Slide are separate unlocks. Goal: receive all 36 unlocks.
    Star Coins: three checks in Palm Beach. PAL disc revision 2 sends pickups immediately;
    other versions use confirmed coin flags on map return after a clear.
    Received Extra Life items are applied on the world map. No gameplay logic or shuffles.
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


@dataclass
class NewerSMBWOptions(PerGameCommonOptions):
    test_mode: TestMode
    diagnostic_checks: DiagnosticChecks
