import unittest
from mochi.engine import Point
from mochi.drag_anim import LiftGesture

class LiftGestureTests(unittest.TestCase):
    def test_hang_settles_without_motion(self):
        g=LiftGesture();g.engage(Point(0,0),0)
        g.move(Point(45,0),.045)
        _,s,t,_,_,_,_=g.sample(.08)
        self.assertLess(s,0)
        self.assertLess(abs(t),abs(s))
        for i in range(9,120):g.sample(i*.01)
        lift,s,t,_,_,_,_=g.sample(1.2)
        self.assertGreater(lift,.99)
        self.assertLess(abs(s),.005)
        self.assertLess(abs(t),.015)

    def test_swing_follows_signed_motion_and_tail_lags(self):
        def swing(dx,dy):
            g=LiftGesture();g.engage(Point(0,0),0.)
            g.move(Point(dx,dy),.05)
            for i in range(6,16):values=g.sample(i*.01)
            return values
        right=swing(40,0);left=swing(-40,0)
        self.assertLess(right[1],-.2)
        self.assertGreater(left[1],.2)
        self.assertLess(abs(right[2]),abs(right[1]))
        down=swing(0,40);up=swing(0,-40)
        self.assertAlmostEqual(down[1],0)
        self.assertLess(down[6],-.15)
        self.assertGreater(up[6],.15)
        self.assertGreater(right[5],.25)

    def test_stationary_lift_wriggles_then_rests_without_false_shake(self):
        g=LiftGesture();g.engage(Point(0,0),0.)
        samples=[]
        for i in range(1,500):
            v=g.sample(i*.01);samples.append(v)
        self.assertFalse(g.shaken)
        self.assertGreater(max(v[5] for v in samples),.45)
        self.assertLess(min(v[5] for v in samples[200:300]),.15)
        self.assertTrue(all(abs(v[1])<1e-8 and abs(v[2])<1e-8 and abs(v[6])<1e-8 for v in samples))

    def test_release_damps_all_art_channels_and_preserves_offset(self):
        g=LiftGesture();g.engage(Point(0,0),0.)
        g.move(Point(40,40),.05);g.sample(.1)
        g.release(.12,offset=Point(20,-12))
        v0,o0=g.settle_sample(.12)
        v1,o1=g.settle_sample(.20)
        self.assertEqual(o0,Point(20,-12))
        self.assertAlmostEqual(o1.x,10.)
        self.assertAlmostEqual(o1.y,-6.)
        for idx in (0,1,2,4,5,6):self.assertAlmostEqual(v1[idx],v0[idx]*.5)
        self.assertIsNone(g.settle_sample(.30))

    def test_swipe_is_not_shake(self):
        g=LiftGesture();g.engage(Point(0,0),0)
        for i in range(1,6):g.move(Point(i*30.,0.),i*.025)
        g.release(.2)
        self.assertIsNone(g.dizzy_phase(.21))

    def test_shake_qualifies_after_multiple_reversals(self):
        g=LiftGesture();g.engage(Point(0,0),0.)
        for i in range(1,5):
            g.move(Point(40. if i%2 else 0.,0.),i*.05)
        self.assertTrue(g.shaken)
        self.assertIsNotNone(g.dizzy_visual(.20))
        during=g.dizzy_visual(.24)
        self.assertIsNotNone(g.dizzy_visual(30.))  # stays dizzy while held
        g.release(.25)
        self.assertIsNotNone(g.settle_sample(.25))
        self.assertIsNone(g.dizzy_phase(.25))
        settling=g.dizzy_visual(.26)
        self.assertGreater(settling[0],during[0])
        self.assertGreaterEqual(settling[1],during[1])
        self.assertLess(g.dizzy_phase(.411),.005)
        self.assertGreater(g.dizzy_phase(.75),0)
        self.assertGreater(g.dizzy_phase(1.7),.5)
        self.assertIsNone(g.dizzy_phase(2.1))
        self.assertIsNone(g.dizzy_visual(2.1))

    def test_slow_moves_and_tiny_jitter_do_not_shake(self):
        for distance,interval in ((4,.01),(50,.3)):
            g=LiftGesture();g.engage(Point(0,0),0.)
            for i in range(1,20):g.move(Point(distance if i%2 else 0.,0.),i*interval)
            self.assertFalse(g.shaken)
            self.assertIsNone(g.dizzy_visual(6.))

    def test_cancelled_shake_never_dizzy(self):
        g=LiftGesture();g.engage(Point(0,0),0.)
        for i in range(1,5):g.move(Point(40. if i%2 else 0.,0.),i*.05)
        g.release(.25,cancel=True)
        self.assertIsNone(g.dizzy_phase(.3))
        self.assertIsNone(g.dizzy_visual(.3))
        self.assertIsNone(g.started)
