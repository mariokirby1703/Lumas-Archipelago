> **0.3.1:** See [current options, items and map behavior](expansion.md). New YAML choices require a new seed; released 0.3.0 seeds can receive the save/swim fixes by preparing them again. Notes below include historical details.

# Deferred ShopSanity

No shops, models, prices or scouting are implemented. The future source entry
point is `Kamek/src/koopatlas/shop.cpp::buyItem(int)`. Do not delay the first
real item/check roundtrip for this feature.

Later design must separate purchase state and currency from physical Star Coins,
scout only eligible locations, persist sold flags, and avoid granting foreign
items as local power-ups. Visibility/mystery modes and original AP models need
a verified resource pipeline, license review and logic preventing currency
softlocks. No shop YAML options are exposed yet.
