# Newer SMBW AP 0.6.3 setup

0.6.3 limits Random Power-up filler to enabled forms, falling back to one random
inventory power-up when none are enabled. A locked Super Mushroom is no longer
needed as an intermediate form: unlocked progressive power-up drops work for Small
Mario and special-form damage drops directly to Small Mario. Native mushroom-first
behavior returns when Super Mushroom is enabled. Existing seeds/saves are compatible:
update the APWorld, restart the client and prepare the same seed with Dolphin closed.

0.6.2 fixes alternate crouch/slide transitions. Ground-pound landing no longer
enters persistent Crouch without its item, and Slope Slide gates the extra landing
entry and native Slip state transitions. Existing seeds/saves remain compatible:
update the APWorld, restart the client and prepare the same seed with Dolphin closed.

0.6.1 updates world/path unlock visuals on the current map. Received rights start
the native reveal animation without leaving the screen; changed level markers
also update colour. Updates wait until movement/another map animation finishes.
Existing seeds/saves are compatible. Update the APWorld, restart the client and
prepare the same seed with Dolphin closed to apply the new native code.

0.6.0 adds Roulette Block Sanity under Sanities (roulette_block_sanity, default on).
It checks each of the eight roulette blocks when its native prize is released.
Create a new seed yourself with the option enabled to include these new locations;
existing seeds retain their checks and do not acquire roulette locations. Install
the APWorld, restart the launcher/client and prepare the selected seed with Dolphin
closed. No seed/player patch is automatically generated during development.

Opening the client or a seed patch does not automatically connect to a server.
Once the matching AP game is live, the client connects to the server address
inside the selected patch file, once per game session. It never uses the last
server as a fallback for this automatic connection. Connect or /connect still
works manually; an intentional disconnect stays disconnected for that session.
An explicit command-line --connect request still connects immediately.

0.5.4 also lets a carried Propeller Box use its native flight with Pickup alone;
Mario's own ground spin, midair spin and Propeller Mushroom remain independent.
Update the APWorld, restart the client and prepare the same seed with Dolphin
closed to apply the game-code change. No new seed or save is required.

0.5.3 always shows the hub's shared walking route between world stops, even without
World Access items or a Palm Beach clear. Each pipe's approach stays hidden and
locked until its corresponding World Access item. Update the APWorld, restart
the client and prepare the same seed with Dolphin closed; no new seed/save needed.

0.5.2 fixes incomplete world-access branches in the blue-pipe hub. Each World
Access item now controls all five paths in that world's approach, including the
visible stop point outside its pipe. Hub world labels no longer require a vanilla
previous-boss clear. Existing seeds/saves are compatible: close Dolphin normally,
update the APWorld, restart the client and prepare the same seed again.

0.5.1 fixes the blackscreen after selecting a save with Level Shuffle enabled.
The game's DVD loader rounds the 856-byte APLevels.bin transfer to 864 bytes;
the native validator now accepts that padding while validating the logical header
and complete permutation. Existing 0.5.0 seeds remain compatible. Close Dolphin
normally, install the updated APWorld, restart the client and prepare the same
seed again before starting Dolphin. No new seed or save is required.

1. Install newer_smbwii.apworld in Archipelago and restart the launcher. Keep only
   one installed copy; a source checkout already loads its own world.
2. Open Options Creator and choose Newer Super Mario Bros. Wii. Configure Locks,
   Sanities, World, Traps, and Miscellaneous. There is no Test Mode.
   See options.md or examples/NewerSMBW_Gameplay.yaml for the current YAML keys.
3. Generate and host your seed yourself. Download your player's .apnewersmbw file.
4. Open Newer SMBW Client from the AP launcher and select that Seed Patch.
5. Select your original NSMBW ISO/RVZ/WBFS/WIA (or main.dol from a complete
   extracted disc), the clean Newer v1.30 ZIP, and Dolphin.
6. Prepare the game and start Dolphin using the generated descriptor. Paths and
   validated mod resources are cached for later preparations. The original game
   and mod ZIP are not overwritten.
7. Connect to your AP room and use native AP save slot 1. Each seed has its own
   save directory. Do not load an old emulator savestate to install new hooks.

Savestates are supported for logic testing: checks and local overrides remain
synchronized after a restore. For `/set`, update the APWorld, Prepare Seed and
restart Dolphin once, then create fresh test states with the new handler loaded.
No new AP seed is required. Previous 0.12.8/0.12.9 states still permit check sync.

Star Coin pickups check and request a native autosave immediately. Gameplay
receipts work in stages; stage-only traps wait for a playable level. Inventory
power-ups are stored for the map menu and require their matching unlock to use.
The normal pause menu can exit an uncleared course. Goal completion is defeating
final Bowser in World 8, not collecting every unlock.

Set death_link: true to join DeathLink. Natural deaths are sent while connected;
received deaths wait until the game can apply native lethal damage. Linked deaths
are suppressed on the outgoing side to prevent echoes. Stale natural deaths are
not replayed on reconnect.

After an APWorld update with new native code, close Dolphin normally, prepare the
seed again and restart the descriptor. Older 0.3.x seed identities/saves are retained
where supported, but their old item pools/options stay as generated. Use the new
YAML keys for new generation. Seed creation is user-managed; normal development
verification does not produce new playable seeds or player patches.

New seeds include coarse world-access logic. Individual path, movement and check
requirements are not yet modeled, so controlled tests may still need local /give
and /remove commands or AP starting inventory. Full gameplay completion is not guaranteed.
Current validation uses Python and compiled PAL2 engine tests, not a complete
Dolphin playtest of every new feature. See testing.md.

Starting World defaults to the standard Random toggle. Special power-ups and map
path/world-access items are mandatory locks. Include Super Mushroom defaults off.
New item names omit Unlock; update any hand-written starting-inventory/item-plando
names accordingly. The supplied example YAML contains the current supported keys.

Version 0.4.2 fixes black/unavailable-looking random-start level nodes. The exact
seed start node is always available, including on an existing save. Neighboring
item-gated paths stay locked. Existing 0.4.x seeds remain compatible; prepare the
same seed again with the updated client/game code and restart Dolphin normally.

Version 0.5.0 adds level shuffle and Flagpole Tip Sanity. Generate a new seed yourself
to include these options/checks; preparing an older seed retains its old placements
and disables the new checks/shuffle. Existing seeds can still receive the music,
switch and blue-connector code fixes after preparation. Update the APWorld, restart
the launcher/client, and prepare through the client so the new game code is included.
