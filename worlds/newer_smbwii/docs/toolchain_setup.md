# Automated dependency installation — 2026-12-22

This records the toolchain installation phase. The subsequent combined game
module and launcher workflow are described in [prototype_status.md](prototype_status.md).

At the user's request, all dependencies required by the pinned Newer Kamek
baseline build were set up automatically. The build was then actually run and
completed successfully, generating **24 binaries for eight variants**.

| Component | Installed location | Verification |
| --- | --- | --- |
| PyYAML 6.0.3, pyelftools 0.32 | Existing repository `.venv` | Imports/preflight and `pip check` passed |
| CodeWarrior MPC55xx/MPC56xx v2.10 Special Edition CLI | `vendor/NewerSMBW/Kamek/tools/cw/` | Official NXP installer, valid Freescale Authenticode signature, successful compilation |
| Bundled CodeWarrior license and runtime DLLs | Same ignored `tools/cw/` directory | Original files extracted unchanged with upstream's `extractCW.sh` mapping |
| devkitPPC Binutils 2.47-2 Windows x64 | `C:/devkitPro/devkitPPC/` | `powerpc-eabi-ld.exe --version` and all eight baseline links succeeded |
| 7-Zip 26.06 extraction utility | Ignored `local/7zip/` | Official MSI unpacked locally using administrative extraction |

CodeWarrior's full IDE and a full devkitPPC GCC/libogc SDK were not needed for
this build. Kamek uses CodeWarrior's compiler/assembler and GNU ld from Binutils.
No persistent system PATH or license environment-variable changes were needed.
The upstream checkout's tracked source is unchanged.

The initial build-only PyYAML 6.0.2 pin conflicted with Archipelago's required
6.0.3. The build requirements were corrected and 6.0.3 restored before final
verification, so the shared project environment remains compatible with AP.

## Download provenance

CodeWarrior came directly from NXP:
https://cache.nxp.com/lgfiles/devsuites/PowerPC/CW55xx_v2_10_SE.exe

Both `downloads.devkitpro.org` and `pkg.devkitpro.org` returned HTTP 403 during
installation. The original Binutils package was therefore downloaded from
Leseratte's archive:
https://wii.leseratte10.de/devkitPro/devkitPPC/r51%20%282026-10-11%29/

The archive did not supply a detached package signature. Its recorded SHA-256
identifies the downloaded file but does not independently authenticate upstream
origin. The mirror provenance is explicit in `manifests/toolchain.lock.json`.
The downloaded official devkitPro Updater was not executed, since its component
servers were unavailable. Use the supported official installer/package manager
when those servers become accessible; do not overlay an unrelated toolchain
over this local installation without reviewing it.

All installer archives, extracted tools, license files and build outputs remain
outside the distributable APWorld and are excluded from Git. No game inputs or
Newer release resources were overwritten.

## Actual baseline build result

Executed from the repository root:

```powershell
.venv/Scripts/python.exe worlds/newer_smbwii/tools/build_newer.py --check
.venv/Scripts/python.exe worlds/newer_smbwii/tools/build_newer.py
```

The preflight passed. The unmodified upstream command printed
`compile successful` and `Built all!`, with exit code 0. Compiler and relocation
warnings remain in the full log; this is not a warning-free build claim.

Outputs: `vendor/NewerSMBW/Kamek/Build_NewerProject/`, with System/DLCode/DLRelocs
files for EU_1, EU_2, US_1, US_2, JP_1, JP_2, KR_3 and TW_4.

Comparison against the supplied local v1.30 release found:

- All **8 System files identical** byte-for-byte.
- All **8 DLCode** and **8 DLRelocs** files different.
- Built DLCode size 496,596 bytes vs release 463,252 bytes.
- Built DLRelocs size 190,748 bytes vs release 187,432 bytes.

The successful build does not resolve source/resource compatibility. An isolated
Dolphin baseline boot and investigation of these differences are still required.
No AP game code was added and no ingame roundtrip was tested in this installation
task. See `local/baseline-build.log` and `local/baseline-build-comparison.json`
for the complete local evidence.
