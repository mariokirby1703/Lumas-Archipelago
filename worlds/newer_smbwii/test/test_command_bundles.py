import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from ..client.unlocks import parse_overrides, WORLD_MASK
from ..client.journal import Journal
from ..Items import MAP_DATA, PATH_ITEMS, PATH_BITS, UNLOCKS, PATH_BIT_COUNT, YOSHI_PATH_ID
from ..Locations import locations_for_slot
from .test_gameplay import manifest

class BundlesAndHousesTest(unittest.TestCase):
    def test_bundle_overrides_are_reversible_and_survive_restart(self):
        with TemporaryDirectory() as directory:
            path=Path(directory)/'journal.json';m=manifest();j=Journal(path,m)
            ap_paths=WORLD_MASK|(1<<PATH_BITS[YOSHI_PATH_ID]);j.remember_progression(ap_paths,5)
            for name in ('powerups','movements','worlds','paths','entrances','switches','all'):
                abilities,paths,_=parse_overrides(name)
                j.override_unlocks(abilities,True);j.override_paths(paths,True)
                self.assertEqual(j.effective_unlocks()&abilities,abilities)
                self.assertEqual(j.effective_paths()&paths,paths)
                j.override_unlocks(abilities,False);j.override_paths(paths,False)
                j=Journal(path,m)
                self.assertFalse(j.effective_unlocks()&abilities)
                self.assertFalse(j.effective_paths()&paths)
                self.assertEqual(j.data['paths'],ap_paths)
                j.clear_overrides()
                self.assertEqual(j.effective_paths(),ap_paths)
            self.assertEqual(WORLD_MASK.bit_count(),14)
            self.assertEqual(parse_overrides('all')[1],(1<<PATH_BIT_COUNT)-1)

    def test_world_names_and_legacy_command_aliases_keep_ids(self):
        for bit,row in enumerate(MAP_DATA['rights']):
            if row['kind']!='world':continue
            self.assertTrue(row['name'].endswith(' Travel Pass'))
            self.assertEqual(PATH_ITEMS[row['name']],0x4E550000+bit)
            self.assertEqual(parse_overrides(row['name'])[1],1<<bit)
            self.assertEqual(parse_overrides(f"World {row['world']:X} Access")[1],1<<bit)
        self.assertEqual(PATH_BITS[YOSHI_PATH_ID],323)

    def test_house_sanities_are_independent_and_legacy_seed_unchanged(self):
        baseline=locations_for_slot({})
        self.assertFalse(any('Music House Complete' in n or n.endswith(' Pipe') for n in baseline))
        for challenge in (False,True):
            for music in (False,True):
                for pipes in (False,True):
                    selected=locations_for_slot(dict(challenge_house_sanity=challenge,music_house_sanity=music,yoshi_house_pipe_sanity=pipes))
                    self.assertEqual(sum(' - Challenge Complete' in n for n in selected),8 if challenge else 0)
                    self.assertEqual(sum(' - Music House Complete' in n for n in selected),11 if music else 0)
                    self.assertEqual(sum(n.endswith(' Pipe') for n in selected),4 if pipes else 0)
