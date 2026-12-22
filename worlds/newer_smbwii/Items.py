from BaseClasses import Item
import json
import pkgutil

GAME = "Newer Super Mario Bros. Wii"
ITEM_ID = 0x4E530001
EXTRA_LIFE_ID = 0x4E530002


class NewerSMBWItem(Item):
    game = GAME


item_name_to_id = {"Diagnostic Receipt": ITEM_ID, "Extra Life": EXTRA_LIFE_ID}
UNLOCKS = {name + " Unlock": code for name, code in
           json.loads(pkgutil.get_data(__package__, "data/unlocks.json")).items()}
UNLOCK_BITS = {code: bit for bit, code in enumerate(UNLOCKS.values())}
item_name_to_id.update(UNLOCKS)


def unlock_mask(items):
    mask = 0
    for item in items:
        code = item.item if hasattr(item, "item") else item
        if code in UNLOCK_BITS:
            mask |= 1 << UNLOCK_BITS[code]
    return mask
