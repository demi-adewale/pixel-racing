import unittest
from engine import Race,Object,TRACKS,center
class EngineTests(unittest.TestCase):
    def test_finish_all(self):
        for i in range(len(TRACKS)):
            r=Race(i); r.objects=[]
            for _ in range(6000):
                r.step(1/60,True,False,0)
                if r.result: break
            self.assertEqual(r.result,'victory'); self.assertGreater(r.total,500*i)
    def test_track_progression(self):
        # All ten tracks are present, and difficulty increases.
        self.assertEqual(len(TRACKS), 10)
        for i in range(1, len(TRACKS)):
            self.assertGreater(TRACKS[i].length, TRACKS[i-1].length)
            self.assertLess(TRACKS[i].road, TRACKS[i-1].road)
        for i in range(len(TRACKS)):
            r = Race(i, seed=42)
            self.assertTrue(r.objects)
            self.assertTrue(all(0 < o.z < r.track.length for o in r.objects))
    def test_timeout(self):
        r=Race(0); r.time=.01; r.step(.02); self.assertEqual(r.result,'defeat')
    def test_coin_and_double(self):
        r=Race(0); r.objects=[Object(0,0,'double'),Object(0,0,'coin')]; r.step(.01); self.assertEqual(r.score,20); self.assertEqual(r.coins,1)
    def test_shield(self):
        r=Race(0); r.objects=[Object(0,0,'shield'),Object(0,0,'cone')]; r.step(.01); self.assertEqual(r.lives,3)
    def test_shield_three_hits(self):
        # Three distinct obstacles are absorbed even in the same update.
        r = Race(0)
        r.objects = [Object(0, 0, 'shield'), Object(0, 0, 'cone'),
                     Object(0, 0, 'rock'), Object(0, 0, 'traffic')]
        events = r.step(.01)
        self.assertEqual(events.count('protected'), 3)
        self.assertEqual(r.lives, 3)
        self.assertEqual(r.shield_hits_left, 0)
        self.assertEqual(r.powers['shield'], 0)
        # The next obstacle costs a life; previously hit objects are ignored.
        r.objects.append(Object(r.z, 0, 'cone'))
        self.assertIn('hit', r.step(.01))
        self.assertEqual(r.lives, 2)

    def test_shield_four_seconds(self):
        # Verify both the initial duration and expiry at exactly four seconds.
        r = Race(0)
        r.objects = [Object(0, 0, 'shield')]
        r.step(.01)
        self.assertEqual(r.powers['shield'], 4)
        for _ in range(239):
            r.step(1/60)
        self.assertGreater(r.powers['shield'], 0)
        r.step(1/60)
        self.assertEqual(r.powers['shield'], 0)
        self.assertEqual(r.shield_hits_left, 0)
        r.objects.append(Object(r.z, 0, 'rock'))
        self.assertIn('hit', r.step(.01))

    def test_shield_refresh_and_oil(self):
        # Oil keeps its original effect; a new shield replenishes charges.
        r = Race(0)
        r.objects = [Object(0, 0, 'shield'), Object(0, 0, 'cone'),
                     Object(0, 0, 'oil')]
        r.step(.01)
        self.assertEqual(r.shield_hits_left, 2)
        self.assertEqual(r.slip, 2.5)
        r.step(1)
        self.assertEqual(r.shield_hits_left, 2)
        # Oil may have moved the car sideways, so place the pickup at its current position.
        r.objects.append(Object(r.z, r.x - center(r.z, r.track), 'shield'))
        r.step(.01)
        self.assertEqual(r.shield_hits_left, 3)
        self.assertEqual(r.powers['shield'], 4)

    def test_collision(self):
        r=Race(0); r.objects=[Object(0,0,'cone'),Object(0,0,'rock')]; r.step(.01); self.assertEqual(r.lives,2)
    def test_power_expiry(self):
        r=Race(0); r.objects=[]; r.powers['boost']=3
        for _ in range(181): r.step(1/60)
        self.assertEqual(r.powers['boost'],0)
if __name__=='__main__': unittest.main()
