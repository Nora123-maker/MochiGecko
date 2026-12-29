import unittest
from PIL import ImageChops
from mochi.sprites import sprite,mixed_action,compose_pose,animation_key
from mochi.actions import act,angry_act,pulse
from mochi.engine import Pose,Point
from mochi.skins import SKINS
from mochi.habitat import habitat_asset,habitat_scene

class TextureLocked(unittest.TestCase):
    def test_action_exact_idle_at_start_and_finish(self):
        for s in SKINS:
            for st in ('feed','affection','hunt'):
                base=sprite(s,'idle',0)
                for p in (0,1):
                    self.assertEqual(act(s,st,p).tobytes(),base.tobytes(),(s,st,p))
    def test_feed_head_keeps_original_identity_pixels(self):
        for s in SKINS:
            p=.25
            # At this phase the head is translated (no rotation). A patch
            # of forehead markings must match the neutral source bytewise.
            from mochi.skins import family
            if family(s)=='leopard':
                down=18*pulse(p,.07,.29,.49,.83);dx=5*pulse(p,.08,.27,.49,.78)
            else:down=20*pulse(p,.06,.27,.68,.91);dx=0
            x,y=180,57
            base=sprite(s,'idle',0).crop((x-10,y-6,x+10,y+6))
            out=act(s,'feed',p).crop((x-10+round(dx),y-6+round(down),x+10+round(dx),y+6+round(down)))
            self.assertEqual(base.tobytes(),out.tobytes(),s)
    def test_angry_forehead_patterns_remain_identical(self):
        from mochi.rig import EYES
        for s in SKINS:
            (lx,ly),(rx,ry)=EYES[(s,'idle')]
            box=(lx+24,max(0,min(ly,ry)-34),rx-24,min(ly,ry)-22)
            base=sprite(s,'idle',0).crop(box)
            self.assertEqual(angry_act(s,.30).crop(box).tobytes(),base.tobytes(),s)
    def test_action_phases_change_but_do_not_use_generated_frame_morph(self):
        for s in SKINS:
            for st in ('feed','affection','hunt'):
                out=[mixed_action(s,st,p).tobytes() for p in (.15,.32,.45,.60,.81)]
                self.assertGreaterEqual(len(set(out)),4,(s,st))
    def test_groom_keeps_crawler_proportions(self):
        for s in SKINS:
            p=Point(0,0)
            for ledge in ('','window','screen'):
                a=Pose(p,'groom',profile=True,ledge=ledge,phase=.15)
                b=Pose(p,'groom',profile=True,ledge=ledge,phase=.42)
                self.assertEqual(animation_key(s,a,0)[0],'ledge' if ledge else 'crawler')
                self.assertNotEqual(compose_pose(s,a,0).tobytes(),compose_pose(s,b,.2).tobytes())
    def test_habitat_art_and_visible_alpha(self):
        for s in SKINS:
            im,perch=habitat_asset(s)
            self.assertLessEqual(im.width,218)
            self.assertGreater(im.getchannel('A').getextrema()[1],240)
            self.assertTrue(0<=perch[0]<im.width and 0<=perch[1]<im.height)
