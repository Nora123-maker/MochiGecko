"""Regression checks for v0.11 low side body, moving joints and anger art."""
import unittest
from math import hypot
from mochi.skins import SKINS
from mochi.puppet import HEAD_SCALE,BODY_WIDTH,part,draw_puppet,side_foot_track,side_spine,foot_track,side_joint,side_leg_config,side_offsets,toe_offset
from mochi.engine import Pose,Point,Rect
from mochi.sprites import compose_pose,animation_key,alpha_hits_window,fit_outside_window

def components(im):
    a=im.getchannel('A').point(lambda p:255 if p>112 else 0)
    a=a.crop(a.getbbox());w,h=a.size;pix=a.load()
    active={(x,y) for y in range(h) for x in range(w) if pix[x,y]}
    sizes=[]
    while active:
        q=[active.pop()]
        for x,y in q:
            for pp in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
                if pp in active:active.remove(pp);q.append(pp)
        sizes.append(len(q))
    return sorted(sizes,reverse=True)

class SideAnatomy(unittest.TestCase):
    def test_side_heads_proportionate_but_normal_idle_art_untouched(self):
        for s in SKINS:
            self.assertLess(HEAD_SCALE[s]*part(s,'head').width/BODY_WIDTH[s],.70)
            front=compose_pose(s,Pose(Point(0,0),'idle'),0)
            side=draw_puppet(s,.25,1.,0,0,0)
            self.assertNotEqual(front.tobytes(),side.tobytes())
    def test_side_limb_joints_are_connected_at_stride_extremes(self):
        for s in SKINS:
            for n in range(12):
                im=draw_puppet(s,n/12,1.4,.9,0,0,tip=.8,front=20,rear=-15)
                cs=components(im)
                self.assertGreater(cs[0],1000)
                self.assertTrue(len(cs)==1 or cs[1]<14,(s,n,cs[:4]))
                self.assertLessEqual(im.getbbox()[3],192)
    def test_slow_walk_support_paws_do_not_slide(self):
        first=side_foot_track(.14,.60,0,150.,183.)
        second=side_foot_track(.24,.60,0,150.,183.)
        self.assertAlmostEqual(second[0]-first[0],-30*(384/224)*.10,places=5)
        self.assertEqual(first[1],second[1])
        # The cycle has no position jump from late swing to next stance.
        a=foot_track(.99999,1,0,150.,183.)
        b=foot_track(0.,1,0,150.,183.)
        self.assertLess(abs(a[0]-b[0])+abs(a[1]-b[1]),.01)
    def test_hips_and_shoulders_have_independent_motion(self):
        a,_,mid,w=side_spine('leopard',.1,1.)
        b,_,_,_=side_spine('leopard',.6,1.)
        self.assertNotEqual(round(a(mid-w*.3),2),round(b(mid-w*.3),2))
        self.assertLess((a(mid-w*.3)-b(mid-w*.3))*(a(mid+w*.3)-b(mid+w*.3)),0)
    def test_relaxed_side_reach_and_planted_ankle(self):
        for s in SKINS:
            center,_,mid,width=side_spine(s,0,0)
            config=side_leg_config(center,mid,width)
            for kind,hip,x,y,far in config:
                # Relaxed posture spreads the two pairs, not four feet
                # tucked directly under the hips and shoulders.
                self.assertGreaterEqual(abs(hip[0]-x),15.)
                self.assertEqual(x>hip[0],kind=='front')
                for motion in (.65,1.,1.8):
                    run=max(0,min(1,motion-1))
                    for i in range(32):
                        foot=side_foot_track(i/32,motion,run,x,y)
                        dx,dy=toe_offset(s,kind,far,0.)
                        ankle=(foot[0]-dx,foot[1]-dy)
                        bend,end=side_joint(hip,ankle,kind=='front')
                        self.assertLess(hypot(end[0]-ankle[0],end[1]-ankle[1]),.001)
    def test_rendered_support_and_small_spine_rock_at_all_phases(self):
        for s in SKINS:
            values=[]
            for i in range(16):
                center,_,mid,width=side_spine(s,i/16,1.)
                values.append(center(mid))
                im=draw_puppet(s,i/16,1.,0.,0.,0.)
                # At least one solid contact paw and no alpha below sill.
                strip=im.getchannel('A').crop((0,187,384,192))
                self.assertGreater(sum(v>100 for v in strip.getdata()),10)
                self.assertLessEqual(im.getbbox()[3],192)
            self.assertLess(max(values)-min(values),1.2)

    def test_angry_poses_have_distinct_art_for_each_skin(self):
        for s in SKINS:
            p=Pose(Point(0,0),'angry',phase=.1)
            q=Pose(Point(0,0),'angry',phase=.8)
            self.assertEqual(animation_key(s,p,1)[0],'angry')
            a=compose_pose(s,p,1);b=compose_pose(s,q,1)
            idle=compose_pose(s,Pose(Point(0,0),'idle'),1)
            self.assertNotEqual(a.tobytes(),b.tobytes())
            self.assertNotEqual(a.tobytes(),idle.tobytes())
            self.assertGreater(a.getchannel('A').getextrema()[1],230)
if __name__=='__main__':unittest.main()
