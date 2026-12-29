import unittest
from mochi.sprites import compose_pose, animation_key, SKINS
from mochi.engine import Pose,Point
from test_tail_groom import component_areas

class IdleArt(unittest.TestCase):
    def test_exact_neutral_endpoints(self):
        for s in SKINS:
            neutral=compose_pose(s,Pose(Point(0,0),'idle'),0)
            for state in ('idle_tail','idle_scan','idle_stretch','idle_eye'):
                for p in (0,1):
                    im=compose_pose(s,Pose(Point(0,0),state,phase=p),0)
                    self.assertEqual(im.tobytes(),neutral.tobytes(),(s,state,p))
    def test_actions_change_with_phase_and_stay_local(self):
        for s in SKINS:
            for state in ('idle_scan','idle_stretch','idle_eye'):
                frames=[]
                for p in (.18,.32,.48,.63,.78):
                    pose=Pose(Point(0,0),state,phase=p)
                    self.assertEqual(animation_key(s,pose,0)[0],'idle_action')
                    im=compose_pose(s,pose,0)
                    self.assertEqual(im.size,(384,384))
                    cs=component_areas(im.getchannel('A'),96)
                    self.assertTrue(cs and cs[0]>8000)
                    self.assertLessEqual(max(cs[1:],default=0),15,(s,state,p,cs[:3]))
                    frames.append(im.tobytes())
                self.assertGreaterEqual(len(set(frames)),3,(s,state))
