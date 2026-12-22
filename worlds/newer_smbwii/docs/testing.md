# Current validation: 0.3.4

51 targeted Python tests and 3,457 subtests pass (output/seed-patch tests excluded).
The combined module compiles all 24 binaries; 620 compiled PAL2 PowerPC checks
pass with explicit engine test doubles. New cases cover the actual emitted
pause-exit instruction, final-Bowser Outro integration, wrong-course/replay
rejection, native clear persistence, all 60 shop purchases, duplicate debit
rejection and restored sold-out history. Client tests require a native journal
fact plus server confirmation for goal, with no unlock collection requirement.
Entrance locks are combined and trap percentages are checked at 0, 37 and 100.
No new seed or seed patch was generated, and no new Dolphin playtest was run.

## Previous option validation: 0.3.3

29 targeted option/gameplay tests and 2,676 subtests pass. All 32 combinations of
the four independent lock toggles and the old group toggles are checked against
item pool, goal requirements and the native baseline settings. Checkpoint sanity
is checked independently in both directions. The compiled game module is unchanged.
No new seed archive or seed-patch artifact was generated for this update.

Seed generation, hosting and seed-patch creation are user-managed. Do not run
Generate.py or create new playable seed/patch artifacts as routine verification;
prefer option tests in memory. Package only the APWorld unless explicitly asked otherwise.

## Previous complete validation: 0.3.2

The expansion has 95 passing Python tests and 2,148 subtests covering selected
movements, sanity filters, all 14 start descriptors, world portal gates, music
permutation integrity, generation, packaging, persistence and transport.
The 24 native binaries compile; 306 PAL2 PowerPC checks pass with explicit engine
test doubles. This is not a full Dolphin playtest of the new expansion.

The new checks include native pickup save requests/retries/deduplication, absence
of fabricated clear flags, shallow/submerged water cases, forced lava damage,
independent power-up/movement pools and the optional thirty-ring set.
Inventory checks cover all eight native slots, receipts on map/in levels,
duplicate acknowledgement, capacity, native save requests, locked stock-use
rejection and unchanged Mario forms. Python checks cover filler weights and
classification, inbox delivery and absence of implicit power-up unlocks.
The 0.3.0 upgrade test retains the seed directory, journal and native save while
replacing the code/config. These are automated engine doubles, not Dolphin playtests.

See [expansion.md](expansion.md) for behavior and seed compatibility.

## Commands

```powershell
$env:AP_TEST_WORLDS = 'newer_smbwii'
.venv/Scripts/python.exe -m pytest worlds/newer_smbwii/test -q --disable-warnings
.venv/Scripts/python.exe worlds/newer_smbwii/tools/build_game_patch.py
.venv/Scripts/python.exe worlds/newer_smbwii/tools/test_native_hooks.py
.venv/Scripts/python.exe worlds/newer_smbwii/build_apworld.py
```

---

## Historical validation records

# Current validation: 0.2.0

- 70 Python tests and 738 subtests pass, including gameplay generation, distinct
  location IDs, event bitset validation, offline checks, absolute unlock commits,
  client restart and durable monotonic unlock reconstruction.
- 210 compiled PAL2 PowerPC cases pass in Unicorn: all eight power-up kinds across
  all eight existing forms, stock rejection, movement gates, distinct spins,
  jump tiers, actual ring-start/eighth-coin hooks, switch profile variants,
  palace colour/cache flags and catalogue-filtered native-save observations.
- All 24 Newer/AP binaries compile. Other disc variants are not playtest-verified.
- Full Dolphin gameplay validation for 0.2.0 is still pending. PPC tests use engine
  test doubles and do not prove complete physics/actor-lifecycle behaviour.

```powershell
$env:AP_TEST_WORLDS = 'newer_smbwii'
.venv/Scripts/python.exe -m pytest worlds/newer_smbwii/test -q --disable-warnings
.venv/Scripts/python.exe worlds/newer_smbwii/tools/build_game_patch.py
.venv/Scripts/python.exe worlds/newer_smbwii/tools/test_native_hooks.py
.venv/Scripts/python.exe worlds/newer_smbwii/build_apworld.py
```

See [gameplay testing](gameplay_testing.md) for the manual test sequence.

---

# Historical transport validation

The table below records the earlier 0.1.x build, not the new gameplay hooks.

# Validation record — 0.1.0 prototype

| Check | Result | Evidence |
| --- | --- | --- |
| World, client, container, installer, mailbox and journal unit tests | Passed | 53 tests plus 46 subtests; includes observed normal-course flag regression and hosted server-address prefill |
| Webhost patch download for an unregistered custom game | Passed | Actual download function returns HTTP 200, correct file suffix and server metadata without a Newer entry in the host patch registry |
| Combined Newer/AP compilation | Passed | 24 binaries; C++ mailbox size/inbox-offset assertions; `local/combined-build.log` |
| Pristine upstream source unchanged | Passed | Tracked upstream diff empty |
| Real supplied Newer ZIP import/install | Passed | 586 MB local ZIP imported; all 1,026 resource fingerprints verified; `local/installation-smoke.log` |
| Cache reuse / seed and save path isolation | Passed | Installer tests, including no original writes and cached import after deleting source ZIP |
| Normal client setup GUI | Passed | Kivy window built, setup tab selected/rendered; `local/client-setup.png` |
| Installed frozen AP launcher/client | Passed | Archipelago 0.6.8 / Python 3.13 loaded the package, found the client entry and prepared the cached seed; `local/frozen-client-smoke.log` |
| Actual Options Creator YAML export | Passed | Newer selected in the source GUI, exported through its normal export function (dialog destination supplied by test); `local/options-creator-yaml/NewerGui.yaml` |
| Installed frozen generator | Passed | Generated the packaged gameplay world using Archipelago 0.6.8; `local/frozen-generation.log` |
| Actual AP server + gameplay client + simulated mailbox | Passed | Three checks, three Extra Life items, acknowledgements and journal cursor; restart did not reapply; `local/game-server-smoke-result.json` |
| Actual Dolphin descriptor boot | Passed for supplied extracted PAL copy | Dolphin 2606a stayed running, SMNP01 was readable and AP signature found in guest RAM; `local/dolphin-boot-result.json` |
| Real native map mailbox binding | Not manually tested | Boot signature is not proof of configured map heartbeat |
| Real Star Coin → server → native Extra Life | Not manually tested | Follow setup.md; automated roundtrip uses a model |
| Native save/reload and other regions | Not manually tested | No invented results |

From repository root:

```powershell
$env:AP_TEST_WORLDS = 'newer_smbwii'
.venv/Scripts/python.exe -m pytest worlds/newer_smbwii/test -q --disable-warnings
.venv/Scripts/python.exe worlds/newer_smbwii/tools/build_game_patch.py
.venv/Scripts/python.exe Generate.py --player_files_path worlds/newer_smbwii/examples --outputpath worlds/newer_smbwii/local/starcoin-generated --seed 24680
.venv/Scripts/python.exe -m worlds.newer_smbwii.tools.smoke_server worlds/newer_smbwii/local/starcoin-generated/AP_99839687692885328572.zip
.venv/Scripts/python.exe worlds/newer_smbwii/build_apworld.py
```

The server smoke tool really starts MultiServer and uses CommonClient. In Star
Coins mode only the mailbox/game side is simulated. It does not execute the C++
item application. The separate Dolphin boot test used a fresh local emulator
user directory, Null video backend and read-only DME observation, then stopped
only its own child process. No user save or original resource was changed.

Remaining manual matrix: first/new save slot 1; map binding; Palm Beach clear
with each coin; failed attempts; item arrival during a level/menu/transition;
map extra-life effect; save and native reload; client/game restart; wrong seed,
slot or ordinary Newer; ambiguous pending delivery; unsupported savestate rollback.
Repeat per region before claiming gameplay support. GUI/file dialogs and Options
Creator should also be checked manually in the installed frozen AP distribution.

The existing environment's optional `_speedups` sandbox-cache warning falls back
to Python LocationStore; its Python-version warning is unrelated to the native
Newer patch. Neither prevented the successful tests above.
