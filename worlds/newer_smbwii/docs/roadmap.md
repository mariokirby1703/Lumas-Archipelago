# Current roadmap

- Implement reachability logic for abilities, selected starting world, shop currency,
  secret exits, tower paths and world access. Current seeds deliberately omit logic.
- Playtest 0.5.0 shuffle, boss returns, flagpole tips, checkpoint, shop, trap, music
  and all fourteen world starts in Dolphin.
- Level shuffle is implemented without logic. Integrate assigned courses and
  their normal/secret exits into reachability logic.
- Playtest the extended fourteen-world hub, reciprocal pipes, camera and World 7
  entry at 7-4 in Dolphin; validate progressive and open route presentation.
- Expand non-PAL2 runtime coverage and implement remaining tracker features.

---

## Historical milestones

# Roadmap

1. **Foundation (done):** module layout, ignored local inputs/checkouts,
   pinned references, read-only inventory, LevelInfo extraction, build preflight,
   diagnostic APWorld/client/container and tests.
2. **Finish research:** extend the feature matrix into a complete runtime audit,
   pin Dolphin parser/patcher references, establish the exact v1.30 source/resource
   match, review all reused license notices.
3. **Mandatory baseline:** toolchain installed and unmodified `cw` source
   compiled successfully (24 outputs). Eight System binaries match the supplied
   release; 16 code/relocation binaries differ. Verify source/resource compatibility
   and boot isolated PAL Newer in Dolphin before claiming the milestone complete.
4. **Combined module and installer (prototype implemented):** versioned mailbox,
   heartbeat, safe map state, combined Newer/AP build, shared cache/overlay,
   save redirect, generated XML/descriptor, launcher setup GUI and automatic start.
   Actual PAL boot and AP signature loading passed; manual gameplay remains pending.
5. **First real roundtrip (next manual milestone):** three Palm Beach Star Coin
   checks and Extra Life application are implemented. Verify the native map binding,
   coin clear, actual life counter, save/reload and reconnect in Dolphin. The actual
   server/client roundtrip has passed with a simulated game mailbox.
6. **Complete data:** Koopatlas extractor, stable real IDs, verified metadata.
7. **Randomizer:** only then gameplay logic, unlocks, goals, power-ups,
   movement, Hammer Suit, DeathLink, trackers and UI.
8. **ShopSanity:** later, after the above works.

Diagnostic IDs occupy a separate provisional namespace. Do not publish these as
real Newer level IDs. The 0.1.0 package is an experimental gameplay transport
test, not a full randomizer.
