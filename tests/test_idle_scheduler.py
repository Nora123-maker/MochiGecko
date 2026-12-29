"""Spontaneous stationary actions never change physical idle/route priority."""
import unittest
from mochi.engine import Gecko,Mode,Point,Rect

class IdleScheduler(unittest.TestCase):
    def make(self,mode=Mode.FOCUS,delay=20):
        g=Gecko(Rect(0,0,1440,900),seed=12,delay=delay)
        g.set_mode(mode)
        return g
    def active(self,g,window=None):
        for i in range(100):
            p=g.update(.1,(i+1)*.1,window)
            if p.state in g.IDLE_ACTIONS:return p
        self.fail('No spontaneous idle action')
    def test_focus_diversity_nonrepeat_cooldown_and_fixed_position(self):
        g=self.make();point=g.home();seen=[];phase=0;last=None;ended=0.
        for i in range(1800):
            t=(i+1)*.1;p=g.update(.1,t,None)
            self.assertEqual(p.point,point)
            self.assertFalse(g.free_roam)
            if p.state in g.IDLE_ACTIONS:
                if last!=p.state:
                    self.assertGreaterEqual(t-ended,5. if not seen else 8.)
                    if seen:self.assertNotEqual(seen[-1],p.state)
                    seen.append(p.state);phase=-1.
                self.assertGreaterEqual(p.phase,phase)
                self.assertLessEqual(p.phase,1.)
                phase=p.phase
            elif last in g.IDLE_ACTIONS:ended=t
            last=p.state
        self.assertGreaterEqual(len(seen),8)
        self.assertEqual(set(seen[:4]),set(g.IDLE_ACTIONS))
    def test_window_exploration_tiers_are_not_delayed(self):
        w=Rect(300,200,600,400)
        for delay in (10,20,30):
            g=self.make(Mode.AUTO,delay)
            seen=[]
            for i in range(int(delay*10)+2):
                t=(i+1)*.1;p=g.update(.1,t,w)
                if p.state in g.IDLE_ACTIONS:seen.append(p.state)
            self.assertTrue(seen)
            self.assertIsNone(g.idle_action)
            self.assertTrue(g.path is not None or g.attached or g.approach_phase is not None or g.portal_elapsed is not None)
            p=g.update(.1,120.,w)
            self.assertTrue(g.free_roam)
            self.assertNotIn(p.state,g.IDLE_ACTIONS)
            p=g.update(.1,270.,w)
            self.assertIsNotNone(g.tree_stage)
            self.assertNotIn(p.state,g.IDLE_ACTIONS)
    def test_no_false_idle_or_interaction_override(self):
        for mode in (Mode.FOCUS,Mode.AUTO,Mode.FOLLOW,Mode.ROAM,Mode.PAUSE):
            g=self.make(mode)
            for i in range(160):
                p=g.update(.1,0,None,Point(200+i,400))
                self.assertNotIn(p.state,g.IDLE_ACTIONS)
        g=self.make()
        home=g.home()
        for i in range(120):
            p=g.update(.1,20,None,Point(home.x,home.y-55),hover=True)
            self.assertNotIn(p.state,g.IDLE_ACTIONS)
    def test_actual_input_cancels_in_place_and_cannot_retrigger(self):
        for action in ('mouse','hover','type','pet','feed','drag','pause','reset','preview','fullscreen'):
            with self.subTest(action=action):
                g=self.make();p=self.active(g);home=p.point
                mouse=None;hover=False;fullscreen=False
                if action=='mouse':
                    g.last_cursor=Point(400,400);mouse=Point(450,400)
                elif action=='hover':mouse=Point(home.x,home.y-55);hover=True
                elif action=='type':g.keypress()
                elif action=='pet':g.pet()
                elif action=='feed':g.feed_now()
                elif action=='drag':g.drag(Point(500,500))
                elif action=='pause':g.set_mode(Mode.PAUSE)
                elif action=='reset':g.reset_home()
                elif action=='preview':g.preview_desktop()
                elif action=='fullscreen':fullscreen=True
                p=g.update(.1,0,None,mouse,hover,fullscreen)
                self.assertIsNone(g.idle_action)
                if action not in ('fullscreen','preview'):
                    self.assertNotIn(p.state,g.IDLE_ACTIONS)
                if action in ('mouse','hover','type','pet','feed','pause','reset'):
                    self.assertLess(p.point.distance(home),.01)
                    self.assertIsNone(g.portal_elapsed)
                if action not in ('drag','pause','preview','fullscreen'):
                    for _ in range(30):
                        p=g.update(.1,0,None)
                        self.assertNotIn(p.state,g.IDLE_ACTIONS)
    def test_no_window_auto_relaxes_before_desktop_and_after_drag(self):
        g=self.make(Mode.AUTO)
        g.drag(Point(500,500));g.release(set_home=True)
        seen=[]
        for i in range(900):
            p=g.update(.1,(i+1)*.1,None)
            self.assertEqual(p.point,Point(500,500))
            if p.state in g.IDLE_ACTIONS:seen.append(p.state)
        self.assertEqual(set(seen),set(g.IDLE_ACTIONS))
        p=g.update(.1,120,None);self.assertTrue(g.free_roam)
        self.assertNotIn(p.state,g.IDLE_ACTIONS)
