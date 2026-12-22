# Compatibility

| Target | Build status | Runtime evidence |
| --- | --- | --- |
| Pinned pristine `cw` Newer source | All 24 baseline binaries compiled | 8 System files identical to supplied release; 16 code/relocation files differ |
| Combined Newer/AP code | 24 binaries compiled, size/offset assertions pass | PAL boot and AP signature loading observed |
| PAL SMNP01, local disc revision byte 2 | EU variants compiled | Dolphin 2606a booted descriptor using extracted game; bound map/coin/item/save test still pending |
| EU_1/EU_2 | Compiled | Only the supplied PAL input boot-smoked; no full gameplay verification |
| US_1/US_2, JP_1/JP_2, KR_3/TW_4 | Compiled | Not gameplay-tested |
| ISO / extracted sys/main.dol | Header validation implemented | Supplied extracted PAL game boot-smoked |
| RVZ / WIA / WBFS / CISO | Delegated to Dolphin; runtime AP binding enforced | Compressed containers not separately tested |
| Native save isolation | Separate XML redirects and paths generated/tested | Actual native save/reload still needs manual verification |

All current native-game functionality is experimental. Successful compilation,
signature discovery, a simulated mailbox or a title boot is not a complete
ingame roundtrip test. There is no universal minimum Dolphin version claim.
The local test used the installed Dolphin 2606a build.
