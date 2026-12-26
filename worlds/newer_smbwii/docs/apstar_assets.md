# APStar asset review

Source supplied by the user:
https://github.com/bavario-lginc/SMG2-Archipelago-Patch/tree/main/SB4P/arc/ObjectData/APStar

The user confirmed permission to reuse these files on 2026-12-26. The four source
files are cached, unchanged, in `notes/allowed_models/APStar/`, together with
`source.json` (URLs, sizes and checksums) and `format-report.json`.

| File | Format | Size |
| --- | --- | ---: |
| APStar.bmd | J3D2/bmd3 model | 45,760 bytes |
| PowerStarColor.brk | J3D1 colour animation | 576 bytes |
| PowerStarColor.btp | J3D1 texture animation | 128 bytes |
| PowerStarColor.bva | J3D1 visibility animation | 96 bytes |

The model has three joints, two shape entries, two materials and three textures.
Newer's model loader uses NW4R BRRES resources; these J3D files cannot be loaded by
simply renaming or replacing a BRRES file. The geometry/materials/textures need
conversion, and colour/texture/visibility animation needs matching engine support.

This completes the requested source/format inspection, not an in-game conversion.
The source files are not included in the APWorld. The previously deferred model
TODOs remain in `notes/todo.txt`: Star Coin/AP pickup models, item-specific shop
models, and one displayed prize/check for multi-item shop slots. No shop or pickup
model was changed by this inspection.
