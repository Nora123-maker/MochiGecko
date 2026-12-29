"""Moss stationary social poses keep one original knitted coat."""
import unittest
from mochi.engine import Point,Pose
from mochi.sprites import compose_pose
from test_tail_groom import component_areas

class GiantIdentity(unittest.TestCase):
    def render(self,state,phase=0.):
        return compose_pose('giant',Pose(Point(0,0),state,phase=phase),0.)
    def test_greeting_is_same_coat(self):
        neutral=self.render('idle')
        for phase in (0.,1.):
            self.assertEqual(self.render('wave',phase).tobytes(),neutral.tobytes())
        for i in range(1,20):
            frame=self.render('wave',i/20.)
            # Head, torso-right and tail retain exact original pixels:
            # only the distal left wrist/foot moves.
            self.assertEqual(frame.crop((0,0,384,145)).tobytes(),neutral.crop((0,0,384,145)).tobytes())
            self.assertEqual(frame.crop((190,155,384,384)).tobytes(),neutral.crop((190,155,384,384)).tobytes())
            self.assertLessEqual(max(component_areas(frame.getchannel('A'),96)[1:],default=0),3)
    def test_rest_is_same_tail_and_forefeet(self):
        base=self.render('idle')
        for state in ('sniff','settle','sleep'):
            frame=self.render(state,.5)
            # The entire outer tail and planted feet keep the same knit;
            # a lowered head may naturally occlude the chest.
            self.assertEqual(frame.crop((262,130,384,384)).tobytes(),base.crop((262,130,384,384)).tobytes())
            self.assertEqual(frame.crop((0,184,384,384)).tobytes(),base.crop((0,184,384,384)).tobytes())
            self.assertLessEqual(max(component_areas(frame.getchannel('A'),96)[1:],default=0),3)
        self.assertNotEqual(self.render('settle').tobytes(),self.render('sleep').tobytes())

if __name__=='__main__':unittest.main()
