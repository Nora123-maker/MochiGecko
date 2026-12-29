import unittest
from PIL import ImageChops
from mochi.sprites import sprite, compose_pose, SKINS, mixed_action
from mochi.proportions import compact_head,HEAD_SCALE,contour
from mochi.engine import Pose,Point

class FrontProportions(unittest.TestCase):
    def test_smaller_head_but_original_feet(self):
        for skin in SKINS:
            base=sprite(skin,'idle',0)
            frame=compose_pose(skin,Pose(Point(0,0),'idle'),0)
            self.assertGreater(frame.getchannel("A").point(lambda a:255 if a>96 else 0).crop((100,0,235,384)).getbbox()[1],base.getchannel("A").point(lambda a:255 if a>96 else 0).crop((100,0,235,384)).getbbox()[1]+8,skin)
            self.assertEqual(frame.crop((0,174,384,384)).tobytes(),
                             base.crop((0,174,384,384)).tobytes(),skin)
            self.assertEqual(frame.getbbox()[3],base.getbbox()[3],skin)

    def test_consistent_front_ratio_on_action_endpoints(self):
        for skin in SKINS:
            idle=compose_pose(skin,Pose(Point(0,0),'idle'),0)
            for state in ('feed','hunt','affection','angry'):
                for p in ((1,) if state=='angry' else (0,1)):
                    action=compose_pose(skin,Pose(Point(0,0),state,phase=p),0)
                    self.assertEqual(idle.tobytes(),action.tobytes(),(skin,state,p))

    def test_preserved_keyboard_and_sleep_feet(self):
        for skin in SKINS:
            for state,idx in [('keyboard',0),('social',1),('social',3)]:
                art=sprite(skin,state,idx);new=compact_head(art,skin,state,idx)
                # Tail tips and faint alpha can precede the head; measure the center crest.
                top=lambda im:im.getchannel('A').point(lambda a:255 if a>96 else 0).crop((145,0,195,384)).getbbox()[1]
                self.assertGreater(top(new),top(art)+3,(skin,state,idx))
                self.assertEqual(new.getbbox()[3],art.getbbox()[3],(skin,state,idx))
                self.assertEqual(art.crop((0,197,384,384)).tobytes(),
                                 new.crop((0,197,384,384)).tobytes(),(skin,state,idx))

    def test_fixed_skin_mapping_during_feed(self):
        for skin in SKINS:
            base=compact_head(sprite(skin,'idle',0),skin)
            # End pose is exactly the corrected neutral artwork, not a new
            # generated drawing to interpolate back into it.
            self.assertEqual(mixed_action(skin,'feed',0).tobytes(),base.tobytes())
            self.assertEqual(mixed_action(skin,'feed',1).tobytes(),base.tobytes())
            self.assertNotEqual(mixed_action(skin,'feed',.4).tobytes(),base.tobytes())

    def test_fruit_bowl_stays_on_floor(self):
        from mochi.actions import ground_bowl, MOUTH
        for s in ('crested','gargoyle','giant'):
            prop=ground_bowl(s)
            ground=sprite(s,'idle',0).getchannel('A').point(lambda a:255 if a>96 else 0).getbbox()[3]
            # Interior base of the bowl is drawn at the same absolute
            # screen coordinates through approach, two licks and recovery.
            x=MOUTH[s][0];y=ground-5
            pixels=[compose_pose(s,Pose(Point(0,0),'feed',phase=p),0).getpixel((x,y))
                    for p in (.15,.27,.39,.61,.85)]
            self.assertEqual(len(set(pixels)),1,s)
            self.assertEqual(pixels[0][3],255,s)

    def test_habitat_world_placement_independent_of_pet(self):
        from mochi.habitat import habitat_placement,habitat_asset
        tree=Point(450.25,280.5)
        for s in SKINS:
            x,y,w,h=habitat_placement(s,tree)
            im,perch=habitat_asset(s)
            self.assertAlmostEqual(x+perch[0]*224/384,tree.x)
            self.assertAlmostEqual(y+perch[1]*224/384,tree.y-40)
            for p in (Point(400,240),Point(410.2,250.3),Point(450.25,240.5)):
                pose=Pose(p,'tree_climb',tree=tree)
                self.assertEqual(habitat_placement(s,pose.tree),(x,y,w,h))
            self.assertAlmostEqual(w,im.width*224/384)
            self.assertAlmostEqual(h,im.height*224/384)

    def test_backing_pixel_snap_is_stable(self):
        from mochi.input import snap_panel_center
        for factor in (1,2):
            expected=Point(100,120)
            for i in range(-15,16):
                p=Point(100+i*.01,120-i*.01)
                self.assertEqual(snap_panel_center(p,factor),expected)
