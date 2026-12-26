import unittest
from types import SimpleNamespace

from ..check_logic import DATA, REQUIREMENTS, check_rule, compile_requirement
from ..Items import UNLOCKS


class State:
    def __init__(self, **items):
        self.items = items

    def has(self, name, player, count=1):
        return self.items.get(name, 0) >= count


class ReviewedLogicTest(unittest.TestCase):
    def rule(self, expression, free=()):
        mask = sum(1 << bit for bit, name in enumerate(UNLOCKS) if name in free)
        return check_rule(SimpleNamespace(player=1, default_unlocks=mask), compile_requirement(expression))

    def test_routes_need_complete_conjunction(self):
        rule = self.rule('Pipe + Run or Pipe + Propeller or Pipe + Yoshi + Yoshi Flutter')
        self.assertFalse(rule(State(Pipes=1)))
        self.assertFalse(rule(State(Run=1)))
        self.assertTrue(rule(State(Pipes=1, Run=1)))
        self.assertTrue(rule(State(**{'Pipes': 1, 'Propeller Mushroom': 1})))
        self.assertFalse(rule(State(Pipes=1, Yoshi=1)))
        self.assertTrue(rule(State(**{'Pipes': 1, 'Yoshi': 1, 'Yoshi Flutter': 1})))

    def test_disabled_locks_and_currency(self):
        self.assertTrue(self.rule('Pipe + Checkpoints', ('Pipes', 'Checkpoints'))(State()))
        rule = self.rule('8 Star Coins')
        self.assertFalse(rule(State(**{'Star Coin': 7})))
        self.assertTrue(rule(State(**{'Star Coin': 8})))

    def test_big_excludes_mini_and_invincibility(self):
        rule = self.rule('Big')
        self.assertFalse(rule(State(**{'Mini Mushroom': 1, 'Super Star': 1})))
        self.assertTrue(rule(State(**{'Fire Flower': 1})))

    def test_import_only_reviewed_rules_and_keep_notes_separate(self):
        self.assertEqual(len(REQUIREMENTS), 188)
        self.assertEqual(REQUIREMENTS[1314127872], ((),))
        self.assertIn('Fire Flower', DATA['powerup_notes']['1314127872'])
        with self.assertRaises(ValueError):
            compile_requirement('Run + Invented Ability')

    def test_c3_does_not_enable_out_of_logic_pipe_only_route(self):
        rule = self.rule('Pipe + Propeller or Pipe + Pickup')
        self.assertFalse(rule(State(Pipes=1)))
        self.assertTrue(rule(State(Pipes=1, Pickup=1)))

    def test_all_nine_real_shops_have_reviewed_currency_rules(self):
        from ..Locations import GAMEPLAY_BASE, SHOP_COSTS, UNUSED_SHOP_LOCATIONS, locations_for_slot
        shops = {name:code for name,code in locations_for_slot({'real_shops':True}).items()
                 if ' - Purchase ' in name}
        self.assertEqual(len(shops),54)
        for name,code in shops.items():
            cost = SHOP_COSTS[(code-GAMEPLAY_BASE-30000) % 6]
            self.assertEqual(REQUIREMENTS[code],((('Star Coin',cost),),),name)
            rule = check_rule(SimpleNamespace(player=1,default_unlocks=0),REQUIREMENTS[code])
            self.assertFalse(rule(State(**{'Star Coin':cost-1})),name)
            self.assertTrue(rule(State(**{'Star Coin':cost})),name)
        self.assertFalse(set(shops.values()) & UNUSED_SHOP_LOCATIONS)
        self.assertTrue(UNUSED_SHOP_LOCATIONS <= set(locations_for_slot({}).values()))
