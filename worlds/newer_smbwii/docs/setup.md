> **0.3.1:** See [current options, items and map behavior](expansion.md). New YAML choices require a new seed; released 0.3.0 seeds can receive the save/swim fixes by preparing them again. Notes below include historical details.

# Newer SMBW 0.2.1 prototype setup

Existing 0.2.0 seeds can be prepared again without regenerating or losing their
save/journal. See [local commands](local_commands.md). Existing 0.1.x patches use a different
native build. Prepare the new patch, then restart Dolphin using its new descriptor;
loading an emulator savestate cannot install the new hooks.

## Create your YAML in the normal launcher

1. Install `newer_smbwii.apworld` in your Archipelago installation and restart
   the launcher. Use one copy only; a source checkout already loads its own world.
2. Open **Options Creator** and select **Newer Super Mario Bros. Wii**.
3. Enter your player name and select **Test Mode = Gameplay** for the new unlock tests. Save the YAML
   into your usual Players folder. This mode has 36 unlock items and 688 checks.
   There is no reachability logic; use a controlled test seed (see
   [gameplay testing](gameplay_testing.md)). **Star Coins** remains the separate
   three-location Palm Beach transport test.
4. Generate the seed normally and host its generated ZIP using an AP server.
   Extract your player's `.apnewersmbw` file from the generated archive.

Version 0.1.1 fixes hosted downloads by declaring the patch extension in the
container manifest. Previously uploaded seeds keep their old stored payload:
if an old room's download returns an HTML error, use the matching player patch
from the original locally generated seed ZIP. Do not substitute another seed's
test patch. Newly generated/reuploaded fixed archives have the download metadata.

## Prepare and launch the game

1. Open **Newer SMBW Client** in the AP launcher. The **Newer Setup** tab opens.
2. Click **Seed Patch** and choose your `.apnewersmbw` file. This sets the AP slot
   name automatically. Hosted patches also fill in the server address; click
   **Connect**. For a locally generated patch without server metadata, enter
   your host/port manually.
3. Click **Original Game** and choose your own NSMBW ISO/RVZ/WBFS/WIA, or
   `sys/main.dol` from a complete extracted game. The original file is referenced,
   never rewritten or duplicated. Keep it at the selected path.
4. Click **Newer v1.30 ZIP** and select the clean mod archive. The importer accepts
   a containing top-level folder, validates all 1,026 supported resource files and
   caches a private copy. It does not import files from an arbitrary different mod.
5. Select **Dolphin** if it was not detected automatically.
6. Click **Prepare & Start Dolphin**. This creates a small seed overlay, uses one
   combined Newer/AP code build and writes a Dolphin Game Mod Descriptor. The
   original Newer loader/mappings are retained; no second game-code loader is used.
7. Enter the AP server address and click **Connect**. Load **native save slot 1**
   in the newly isolated AP save area. Do not select a normal Newer save or savestate.

For subsequent seeds, only select the new seed patch and prepare it. Original
game/Dolphin paths and the resource cache are remembered. The original ZIP may
be removed after successful import. The **Automatically start Dolphin when opening
a seed patch** checkbox enables launching after cached preparation on patch-open.

## First real game test

1. On the world map, `/status` should report the correct AP slot and game state.
2. Enter **Palm Beach** and collect its three Star Coins. On verified **PAL disc
   revision 2**, the client immediately journals and sends each pickup. The AP
   check survives a failed level attempt; it is not conditional on clearing.
3. Finish the level and return to the map. Other supported build variants still
   use their confirmed level-clear coin flags here. The immediate observer is
   deliberately limited to the exact PAL revision/function bytes verified live.
4. The AP server sends the placed items. Local Extra Life items should increase
   the first player's lives on the map; the client waits for native acknowledgement.
5. Use Newer's normal native Save/Quick Save before closing Dolphin. Reconnect
   the client and confirm checks/items are retained without duplicate lives.

The prototype has an at-most-once client journal for consumables. A crash before
native saving can lose an unsaved life; it is not replayed automatically. An
interrupted unacknowledged delivery blocks for recovery; `/discard_pending`
explicitly skips that item and accepts possible loss. See [save_system.md](save_system.md).
Savestate rollback is not supported as a way to restore AP consumable history.

**Validation limit:** PAL boot and the presence of the compiled AP signature were
tested in Dolphin. The actual hands-on pickup/item/save roundtrip still needs this
manual test. Other variants are compiled, not claimed to be gameplay-validated.

## Source checkout / command line

```powershell
# Generate one gameplay test player from the supplied example:
.venv/Scripts/python.exe Generate.py --player_files_path worlds/newer_smbwii/examples --outputpath worlds/newer_smbwii/local/starcoin-generated --seed 24680
# Open a seed with the same client used by the launcher:
.venv/Scripts/python.exe -m worlds.newer_smbwii.client.client path/to/player.apnewersmbw
```

`--game`, `--newer-zip`, `--dolphin`, `--cache-dir`, `--prepare-only`, `--autostart`, `--attach`
and `--nogui` are also available. The runtime dependency is dolphin-memory-engine;
the existing local source environment and installed AP distribution both have it.
`--attach` prepares the cached installation without starting another Dolphin
instance, for updating/restarting just the client while the game stays open.

For server-only testing, choose **Test Mode = Diagnostic** and send `/check N`.
The `diagnostic_checks` option applies only to that mode. Its example YAML is
in `examples/diagnostic/`; manual `/check` commands are refused in Star Coins mode.
