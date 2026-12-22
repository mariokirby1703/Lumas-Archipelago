# Star Coin persistence (0.3.1)

Actual pickups immediately set their native SaveBlock coin bit and start a normal
native asynchronous save through Newer's save API. No clear, exit or manual save
is required. If a write is already active, the request waits for the next available
stage/map tick. Multiple pickups during a write trigger a follow-up save. Only
coin bits are set; this never manufactures a level clear or secret exit.

The native save remains seed-isolated. The client also persists each observed
check through flush/fsync and atomic replacement before sending it to AP, so
server connectivity is not required for retaining observed checks. Give a native
save write time to finish before terminating Dolphin. An abrupt kill during a
write is not a guaranteed durable save.

Consumable item recovery still follows the intent/ack journal described below;
this pickup fix does not add crash-safe replay of previously acknowledged filler.

---

## Historical save and recovery notes

# Prototype saves and item recovery

Version 0.1.2 additionally journals verified live PAL revision 2 Palm Beach pickup
flags immediately. The observer is read-only and requires the bound native AP
mailbox, original function fingerprint, normal non-replay stage, stable level
identity, no scene transitions and save slot 1. Once journaled, a check survives
death/retry or client restart and is deduplicated by the server. It does not
force a vanilla coin icon or native save flag: native coin persistence still
follows Newer's own clear/save behavior. Consumable item handling below is unchanged.

Each seed/slot/build has a private external Riivolution save directory with
`clone=false`, plus a durable client journal in the seed directory. The prototype
uses only native save slot 1. No unknown SaveBlock padding is repurposed.

The native patch reads Palm Beach's existing SaveBlock coin flags and updates
the existing player life counters when applying Extra Life. The game acknowledges
only after application on the normal world map, with no active native save write.
Players must use Newer's native Save/Quick Save to persist those changes before
closing Dolphin. Actual native save/reload behavior remains a manual test item.

The server is authoritative for registered checks and received-item history.
The client journal stores seed/slot/build identity, confirmed checks, applied
item cursor, native session/cursor and one pending delivery. Writes use atomic
replacement after flush/fsync. An item intent is persisted before writing the
mailbox; the cursor advances only after native acknowledgement.

- Client restart in the same game session: the pending item can be reconciled
  against the game's acknowledged index without duplicate application.
- Normal game restart after acknowledged delivery: the client does not replay
  acknowledged consumables. Load the native AP save to retain the lives.
- Game restart during an unacknowledged delivery: processing stops because it
  is ambiguous whether that life was applied. `/discard_pending` explicitly
  skips that item, accepting possible loss instead of risking duplicate lives.
- Savestate/native cursor behind the journal: processing refuses the rollback.
  Restart Dolphin and load the native AP save. Do not delete the journal.
- Server history shorter than the journal: no new consumable is delivered while
  history is inconsistent or still synchronizing.

This is an **at-most-once prototype**, not a transactional native AP save system.
A game crash before native saving can lose an acknowledged unsaved life; it is
not automatically re-granted. Full crash-consistent persistence requires a future
game-owned AP save format. Do not describe the current journal as exactly-once
persistence across arbitrary crashes or savestate restores.
