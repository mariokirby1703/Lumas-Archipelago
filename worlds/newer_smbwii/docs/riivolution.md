# Installer and Riivolution

The input ZIP is validated against 1,026 resource fingerprints from the supplied
v1.30 installation. These identify the supported local resource set; they are
not an independently authenticated official-release hash baseline. All ZIP
entries are checked for traversal, Windows aliases/reserved names, duplicate
case-insensitive paths, symlinks, encryption and expansion/file-count limits.
Import uses a unique cache staging directory and only publishes a validated copy.

Cache layout under Archipelago's `.cache/newer_smbwii`:

- `resources/<zip-sha256>/`: one complete validated Newer resource copy.
- `code/<build-id>/NewerRes/`: one compiled combined Newer/AP code set.
- `seeds/<seed-slot-build>/`: seed manifest, APConfig overlay, XML/descriptor and journal.
- `saves/<seed-slot-build>/`: external native save redirection, `clone=false`.
- `setup.json`: private remembered input paths and auto-start preference.

The cached original `newercore` XML retains its 34 memory patches, 38 resource
folder mappings, region guards and `Loader.bin` bootstrap. Its root is adjusted
to the shared resource cache. The same choice additionally enables an ordered
`newerap` resource patch, which overlays combined code and the seed APConfig.
This is not a second loader: there is exactly one Newer bootstrap/code system.

Dolphin applies files before folders within each patch. A later resource patch
is therefore necessary; adding file overrides into newercore would allow its
folder mappings to overwrite them. All external paths are resolved relative to
the descriptor's SD root inside the cache. No hardlinks or original-asset edits.

The generated Game Mod Descriptor uses Dolphin's version-1 schema and refers
to the selected original disc image or complete extracted `sys/main.dol`.
ISO boot headers are checked; compressed-container disc identity is delegated
to Dolphin and the bound game mailbox. Wrong games/ordinary Newer cannot satisfy
the AP protocol check. Dolphin starts using `--exec <descriptor>`.

Parser, patch-order and descriptor behavior were checked against Dolphin's
actual `RiivolutionParser.cpp`, `RiivolutionPatcher.cpp` and `GameModDescriptor.cpp`.
PAL boot and loading the AP mailbox signature were tested. Native save persistence
and the complete pickup/item roundtrip still require hands-on validation.
