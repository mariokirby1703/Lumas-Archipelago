# NSMBW AP declared option inventory

Generated from the exact reference commit in `manifests/upstream.lock.json`.
This inventories every annotated `NSMBWOptions` field. A declaration is **not**
proof of complete game-side implementation. Each field still requires a traced
generation/client/patch path and runtime tests before parity can be claimed.
This inventory belongs to the initial reference survey. The current native
transport prototype is documented in [prototype_status.md](prototype_status.md);
full reference gameplay features remain unported.
See [feature_matrix.md](feature_matrix.md) for the initial implementation survey.

| Field | Option type | Source line | Newer status |
| --- | --- | --- | --- |
| `level_completion` | `LevelCompletion` | 747 | Not ported |
| `shortcuts_sanity` | `ShortcutSanity` | 748 | Not ported |
| `hint_movie_sanity` | `HintMovieSanity` | 749 | Not ported |
| `starcoin_sanity` | `StarcoinSanity` | 750 | Not ported |
| `include_inventory_powerups` | `IncludeNumberInventoryItems` | 751 | Not ported |
| `inventory_item_hints_percentage_chance` | `InventoryItemHintsPercentageChance` | 752 | Not ported |
| `oneups_sanity` | `OneupsSanity` | 753 | Not ported |
| `nintynine_coin_sanity` | `NintyNineCoins` | 754 | Not ported |
| `red_coin_ring` | `RedCoinRing` | 755 | Not ported |
| `roulet_block` | `RouletBlock` | 756 | Not ported |
| `block_sanity` | `BlockSanity` | 757 | Not ported |
| `kill_enemies` | `KillEnemies` | 758 | Not ported |
| `top_off_flagpole` | `TopOffFlagpole` | 759 | Not ported |
| `ambush_sanity` | `AmbushSanity` | 760 | Not ported |
| `toadhouse_sanity` | `ToadHouseSanity` | 761 | Not ported |
| `randomize_powerups` | `RandomizePowerups` | 764 | Not ported |
| `randomize_abilites` | `RandomizeAbilities` | 765 | Not ported |
| `abilites_included` | `AbilitiesIncluded` | 766 | Not ported |
| `randomize_level_elements` | `RandomizeLevelElements` | 767 | Not ported |
| `level_elements_included` | `LevelElementsIncluded` | 768 | Not ported |
| `randomize_enemies` | `RandomizeEnemies` | 769 | Not ported |
| `enemies_included` | `EnemiesIncluded` | 770 | Not ported |
| `randomize_progressives` | `RandomizeProgressives` | 771 | Not ported |
| `alternative_goal` | `AlternativeGoal` | 774 | Not ported |
| `logic_difficulty` | `LogicDifficulty` | 775 | Not ported |
| `logic_outside_powerup` | `LogicOutsidePowerups` | 776 | Not ported |
| `starting_world` | `StartingWorld` | 777 | Not ported |
| `starcoin_requirement_world_unlock` | `StarcoinRequirementWorldUnlock` | 778 | Not ported |
| `world9_unlock_condition` | `World9UnlockCondition` | 779 | Not ported |
| `hint_movie_shop_price_logic` | `HintMovieShopPriceLogic` | 780 | Not ported |
| `hint_hint_movies` | `HintHintMovies` | 781 | Not ported |
| `starcoin_shop_multiplier` | `StarCoinShopMultiplier` | 782 | Not ported |
| `world_comp_priority` | `WorldCompPriority` | 783 | Not ported |
| `important_early_items` | `ImportantEarlyItems` | 784 | Not ported |
| `world_unlock` | `WorldUnlock` | 785 | Not ported |
| `level_unlock` | `LevelUnlock` | 786 | Not ported |
| `excluded_worlds` | `ExcludedWorlds` | 787 | Not ported |
| `amount_support_received` | `AmountSupportReceived` | 789 | Not ported |
| `filler_items` | `FillerItems` | 790 | Not ported |
| `trap_items` | `TrapItems` | 791 | Not ported |
| `trap_chance` | `TrapChance` | 792 | Not ported |
| `percentage_filler_forced_local` | `PercentageFillerForcedLocal` | 793 | Not ported |
| `goal_starcoin_unlock` | `GoalStarcoinRequirement` | 796 | Not ported |
| `goal_world_unlock` | `GoalWorldRequirement` | 797 | Not ported |
| `goal_level_unlock` | `GoalLevelRequirement` | 798 | Not ported |
| `death_link` | `DeathLink` | 800 | Not ported |
| `death_link_group` | `DeathLinkGroup` | 801 | Not ported |
| `death_link_amnesty` | `DeathLinkAmnesty` | 802 | Not ported |
| `death_link_grace` | `DeathLinkGrace` | 803 | Not ported |
| `starcoin_collect_immediately` | `StarCoinCollectImmediately` | 804 | Not ported |
| `modifier_multiplier_percentage` | `ModifierMultiplierPercentage` | 806 | Not ported |
| `enemy_shuffle` | `EnemyShuffle` | 808 | Not ported |
| `music_shuffle` | `MusicShuffle` | 809 | Not ported |
| `background_shuffle` | `BackgroundShuffle` | 810 | Not ported |
| `pallet_shuffle` | `PalletShuffle` | 811 | Not ported |
| `tile_sheet_shuffle` | `TileSheetShuffle` | 812 | Not ported |
| `level_shuffle` | `LevelShuffle` | 814 | Not ported |
| `level_shuffle_boss_lock` | `LevelShuffleBossLock` | 815 | Not ported |
| `level_shuffle_enemy_ambushes` | `LevelShuffleEnemyAmbushes` | 816 | Not ported |
| `level_shuffle_coin_world` | `LevelShuffleCoinWorld` | 817 | Not ported |
| `level_shuffle_cannons` | `LevelShuffleCannons` | 818 | Not ported |
| `level_shuffle_plando` | `LevelShufflePlando` | 819 | Not ported |
| `level_shuffle_remove` | `LevelShuffleRemove` | 820 | Not ported |
| `enemies_shuffle` | `EnemieShuffle` | 823 | Not ported |
| `entrance_randomizer` | `EntranceRandomizer` | 825 | Not ported |
| `start_inventory_from_pool` | `StartInventoryPool` | 828 | Not ported |
