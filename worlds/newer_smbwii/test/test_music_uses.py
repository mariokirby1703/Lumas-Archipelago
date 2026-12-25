from collections import Counter
import json
from pathlib import Path
import random
import struct
from tempfile import TemporaryDirectory
import unittest

from ..music import balanced_uses, prepare_music_uses
from ..protocol import settings_bytes


class MusicUsesTest(unittest.TestCase):
    def test_balanced_deterministic_bags_without_normal_hurry_pairing(self):
        uses=list(range(211));streams=list(range(11))
        a=list(balanced_uses(uses,streams,random.Random(42)))
        self.assertEqual(a,list(balanced_uses(uses,streams,random.Random(42))))
        for column in (1,2):
            counts=Counter(row[column]for row in a)
            self.assertLessEqual(max(counts.values())-min(counts.values()),1)
        self.assertTrue(any(normal!=hurry for _,normal,hurry in a))

    def test_user_assets_produce_sorted_use_table_and_local_aliases(self):
        root=Path(__file__).resolve().parents[1]/'notes/Newer Super Mario Bros Wii Mod Files/NewerSMBW'
        if not (root/'Stages').is_dir():self.skipTest('Optional user assets unavailable')
        with TemporaryDirectory() as directory:
            mappings=prepare_music_uses(root,Path(directory),'music-unit-test')
            data=(Path(directory)/'APMusic.bin').read_bytes()
            magic,version,count=struct.unpack_from('>8sII',data)
            self.assertEqual((magic,version),(b'APMUS001',1))
            self.assertEqual(len(data),16+count*24)
            keys=[struct.unpack_from('>I',data,16+i*24)[0]for i in range(count)]
            self.assertEqual(keys,sorted(set(keys)))
            self.assertGreater(count,100)
            aliases=[data[16+i*24+4:16+i*24+24].split(b'\0')[0] for i in range(count)]
            self.assertEqual(len(mappings),len(set(aliases))*2+1)
            report=json.loads((Path(directory)/'music-uses.json').read_text())
            for tempo in ('normal','hurry'):
                counts=Counter(row[tempo] for row in {row['group']:row for row in report}.values())
                self.assertLessEqual(max(counts.values())-min(counts.values()),1)
            self.assertTrue(all(path.is_file() for _,path in mappings))
            castle=[row for row in report if row['key']//256==66] # 2-Castle, physical 1*42+24.
            ordinary=[row for row in castle if row['group']%256==105]
            self.assertGreater(len(ordinary),2)
            self.assertEqual(len({row['alias'] for row in ordinary}),1)
            self.assertTrue(any(row['group']%256==156 and row['alias']!=ordinary[0]['alias'] for row in castle))
            self.assertTrue(struct.unpack_from('>I',settings_bytes({'slot_data':{'music_shuffle':True}}),16)[0]&65536)
