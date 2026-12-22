# Baseline Newer build

Pinned source: `manifests/upstream.lock.json`. The ignored `vendor/NewerSMBW`
checkout is the complete `cw` upstream at that commit, without AP modifications.
The user-supplied mod assets declare 1.30; matching this source to those assets
remains an explicit prerequisite, not an assumption.

## Windows prerequisites

1. Python 3 and the build-only packages:
   `.venv/Scripts/python.exe -m pip install -r worlds/newer_smbwii/requirements-build.txt`.
2. devkitPPC at upstream's default `C:/devkitPro/devkitPPC`. The CodeWarrior build
   invokes devkitPPC's `powerpc-eabi-ld.exe` for linking.
3. Legitimately installed NXP CodeWarrior Special Edition for
   MPC55xx/MPC56xx v2.10. Follow the pinned upstream `readme.md` installation
   instructions. Copy its Command Line Tools component (EXEs **and DLLs**) into
   `vendor/NewerSMBW/Kamek/tools/cw/`. Kamek actually invokes `mwcceppc.exe` and
   `mwasmeppc.exe`; it does not use CodeWarrior's linker.
4. Place your licensed `license.dat` in that directory, or set `LM_LICENSE_FILE`
   to your installed license. No compiler/license files belong in Git or APWorld.

Run:

```powershell
.venv/Scripts/python.exe worlds/newer_smbwii/tools/build_newer.py --check
.venv/Scripts/python.exe worlds/newer_smbwii/tools/build_newer.py
```

Preflight checks the exact upstream commit, tracked-source cleanliness and key
dependencies, and writes `local/build-preflight.json`. It is not a substitute
for running the compiler: additional missing DLLs or license errors may still
surface during compilation.

Verified upstream command: from `Kamek/`, `python makeGame.py NewerProject.yaml`.
That first runs `tools/mapfile_tool.py`, then `tools/kamek.py` with
`--no-rels --use-mw --fast-hack`, then renames generated loader/code/relocation
files. Expected output: `Kamek/Build_NewerProject/` containing
`System*.bin`, `DLCode*.bin`, `DLRelocs*.bin` for EU_1, EU_2, US_1, US_2,
JP_1, JP_2, KR_3 and TW_4 (24 files). These belong in an isolated installation's
`NewerRes/`, never directly in the original inputs.

## Installed toolchain and successful baseline build

The missing dependencies were installed on 2026-12-22 at the user's request.
PyYAML 6.0.3 and pyelftools 0.32 are installed in the existing project venv.
CodeWarrior's official Special Edition installer was downloaded from NXP and
its Freescale Authenticode signature validated. The command-line tools and
bundled license were extracted using the exact file mapping in upstream's
`extractCW.sh`; the complete IDE was not installed.

The official devkitPro download and package servers returned HTTP 403. The
required `devkitppc-binutils` 2.47-2 Windows x64 package was therefore obtained
from Leseratte's Wii toolchain archive and installed under `C:/devkitPro/`.
This is the linker/binutils component needed for this CodeWarrior-based build,
not a complete GCC/Wii SDK installation. The mirror provided no detached
signature; its locally recorded SHA-256 is provenance, not independent proof
of upstream authenticity. See [toolchain_setup.md](toolchain_setup.md).

**The unmodified pinned Newer source now builds successfully: 24 binaries across
all eight upstream variants.** Tracked upstream source remained unchanged.
The log contains relocation warnings and is retained in `local/baseline-build.log`.
Eight System files exactly match the local 1.30 release; all eight DLCode and
eight DLRelocs files differ. Compilation alone does not establish v1.30 resource
compatibility. That investigation and an isolated Dolphin boot are still
required before claiming complete gameplay compatibility. The experimental
combined module is now built separately using
`.venv/Scripts/python.exe worlds/newer_smbwii/tools/build_game_patch.py`.
Its source copy and log remain under ignored `local/`; the pristine checkout is
unchanged. PAL descriptor boot and AP signature loading passed after integration.
Players use the packaged compiled code and do not need this compiler toolchain.

## Linux and Bootstrap

Upstream's modern Kamek build supports Python 3 with Wine for CodeWarrior and
devkitPPC at `/opt/devkitpro/devkitPPC`. This wrapper follows those defaults;
Linux execution has not been tested. The separate `Bootstrap/` source is legacy:
upstream documents Python 2 and WSL-specific setup. Do not claim that Bootstrap
is a reproducible Python 3 build. Preserve the official release bootstrap until
there is a demonstrated need and a separately verified rebuild.

Upstream instructions and license:
https://github.com/Newer-Team/NewerSMBW/blob/95ba24b0babd457333b9daf7067c8248ec8e34f5/readme.md
