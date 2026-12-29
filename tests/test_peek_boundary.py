"""Rendered geometry and engine-level coverage for the fixed-window peek."""
import unittest
from math import floor
from mochi.engine import Gecko,Rect,Point,Pose,Mode
from mochi.sprites import SKINS,compose_pose,window_occlusion

class PeekBoundary(unittest.TestCase):
    def setUp(self):
        self.screen=Rect(0,0,1440,900)
        self.window=Rect(300,200,600,400)
        self.g=Gecko(self.screen,seed=30)
        self.g.set_mode(Mode.ROAM)
        self.anchor=self.arm_peek(self.window)

    def arm_peek(self,window):
        g=self.g
        g.last_window=window;g.path=g._make_path(window)
        g.progress=g.path.nearest(Point(window.x+window.w/2,window.y-38))
        q,a=g.path.at(g.progress)
        self.assertTrue(g._valid_peek(q,a))
        g.attached=True;g.pose=Pose(q,'idle',a)
        g._begin_peek(q)
        return q

    def test_all_peek_frames_fixed_anchor_head_only_for_each_skin(self):
        g=self.g
        start_progress=g.progress;seen=0;visible=0
        entry_alpha=[];exit_alpha=[]
        for i in range(172):
            # Quick sweeping mouse, deliberate hover: eyes may follow but body
            # cannot walk to the cursor or change its window contact position.
            mx=self.anchor.x+(-1)**i*65.
            my=self.anchor.y+(-1)**i*20.
            p=g.update(1/45,30,self.window,Point(mx,my),hover=False)
            self.assertEqual(p.point,self.anchor)
            self.assertEqual(g.progress,start_progress)
            if p.state!='peek':
                if g.peek_start is not None:
                    if i<25:entry_alpha.append(p.opacity)
                    if i>145:exit_alpha.append(p.opacity)
                continue
            seen+=1
            self.assertEqual(p.angle,0.)
            self.assertFalse(p.profile)
            edge=floor(192.+(self.window.y-p.point.y)*384/224.)
            self.assertLessEqual(round(p.lift)+edge,123)
            # Render the actual texture and the exact AppKit occlusion helper.
            # No solid pixel may spill below the real sill, including lateral
            # or lower rectangle edges.
            if i%5==0:
                for skin in SKINS:
                    im=window_occlusion(compose_pose(skin,p,g.clock),p,self.window)
                    box=im.getbbox()
                    self.assertIsNone(im.getchannel('A').crop((0,edge,384,384)).getbbox(),(skin,p,box))
                    if box:
                        visible+=1
                        self.assertLessEqual(box[3]-box[1],105,(skin,p,box))
        self.assertGreater(seen,110)
        self.assertGreater(visible,len(SKINS)*4)
        self.assertTrue(entry_alpha)
        self.assertTrue(exit_alpha)
        self.assertGreater(entry_alpha[0],entry_alpha[-1])
        self.assertLess(exit_alpha[0],exit_alpha[-1])

    def test_valid_moving_window_preserves_exact_local_anchor(self):
        g=self.g;w=self.window
        for _ in range(35):p=g.update(1/45,30,w)
        self.assertEqual(p.state,'peek')
        local=Point(p.point.x-w.x,p.point.y-w.y)
        for i in range(1,31):
            w=Rect(self.window.x+i*1.7,self.window.y+i*.6,self.window.w+i*.9,self.window.h)
            p=g.update(1/45,30,w,Point(w.x+280,w.y),hover=False)
            self.assertEqual(p.state,'peek')
            self.assertAlmostEqual(p.point.x-w.x,local.x,places=7)
            self.assertAlmostEqual(p.point.y-w.y,local.y,places=7)
            self.assertTrue(g._valid_peek(p.point,p.angle))

    def test_window_disappears_or_moves_offscreen_without_revealing_stale_body(self):
        for invalid in (None,Rect(300,-400,600,400),Rect(300,200,100,400),Rect(300,200,600,60)):
            g=self.g;self.arm_peek(self.window)
            for _ in range(35):p=g.update(1/45,30,self.window)
            self.assertEqual(p.state,'peek')
            p=g.update(1/45,30,invalid)
            self.assertIsNone(g.peek_start)
            self.assertIsNone(g.peek_anchor)
            self.assertEqual(p.opacity,0.)
            self.assertNotEqual(p.state,'peek')
            for _ in range(24):
                p=g.update(1/45,30,invalid)
                self.assertTrue(self.screen.contains(p.point))
                self.assertNotEqual(p.state,'peek')

    def test_narrow_short_windows_cannot_leak_body_around_mask(self):
        g=self.g
        for rect in (Rect(300,200,120,300),Rect(300,200,600,80)):
            g.last_window=rect
            self.assertFalse(g._valid_peek(Point(rect.x+rect.w/2,rect.y-38),0.))

    def test_actual_hover_cancels_peek_and_returns_home(self):
        g=self.g
        for _ in range(35):p=g.update(1/45,30,self.window)
        self.assertEqual(p.state,'peek')
        g.last_cursor=Point(self.anchor.x-30,self.anchor.y-10)
        p=g.update(1/45,0,self.window,Point(self.anchor.x,self.anchor.y-10),hover=True)
        self.assertIsNone(g.peek_start)
        self.assertIsNone(g.peek_anchor)
        self.assertIsNotNone(g.portal_elapsed)
        self.assertLess(p.opacity,1.)
        for _ in range(24):p=g.update(1/45,125,self.window)
        self.assertEqual(p.point,g.home())
        self.assertFalse(p.free_roam)

    def test_idle_tier_change_waits_until_peek_is_retracted(self):
        g=self.g
        for i in range(172):
            p=g.update(1/45,125,self.window)
            self.assertEqual(p.point,self.anchor)
            self.assertFalse(p.free_roam)
        p=g.update(1/45,125,self.window)
        self.assertTrue(g.free_roam)
        self.assertNotEqual(p.state,'peek')

if __name__=='__main__':unittest.main()
