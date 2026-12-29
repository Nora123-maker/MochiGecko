"""Regression: every skin has a cut-out tail, not a whole-sprite tail mesh."""
import unittest
from PIL import Image,ImageChops,ImageDraw
from mochi.rig import TAILS, TAIL_MOTION, isolated_tail, bend_isolated_tail, tail_layer
from mochi.sprites import SKINS,sprite,compose_pose
from mochi.engine import Pose,Point

def rgba_difference(a,b,mask=None):
    diff=ImageChops.difference(a,b)
    for channel in diff.split():
        if mask is not None:channel=ImageChops.multiply(channel,mask)
        if channel.getbbox():return True
    return False

class FrontTail(unittest.TestCase):
    def test_species_specific_masks(self):
        masks=[]
        for skin in SKINS:
            for state in ('idle','keyboard','walk'):
                self.assertIn((skin,state),TAILS)
                masks.append(tuple(TAILS[(skin,state)][1]))
        self.assertEqual(len(set(masks)),len(masks))

    def test_all_protected_original_pixels_are_identical(self):
        for skin in SKINS:
            for state in ('idle','keyboard'):
                with self.subTest(skin=skin,state=state):
                    base=sprite(skin,state,0)
                    pivot,cut,protected,part=isolated_tail(base,skin,state)
                    self.assertIsNotNone(part.getchannel('A').getbbox())
                    # The isolated cutout contains no original face, torso
                    # or keyboard pixels marked protected.
                    self.assertIsNone(ImageChops.multiply(part.getchannel('A'),protected).getbbox())
                    self.assertFalse(rgba_difference(base,tail_layer(base,skin,state,0,0)))
                    for wag,tip in ((1,1),(-1,-1),(0,1),(0,-1),(.6,-.5),(-.6,.5)):
                        moved=tail_layer(base,skin,state,wag,tip)
                        self.assertFalse(rgba_difference(base,moved,protected))
                        self.assertFalse(rgba_difference(base.crop((95,20,220,190)),moved.crop((95,20,220,190))))
                        self.assertTrue(rgba_difference(base,moved))

    def test_free_tip_moves_but_hip_socket_stays_exact(self):
        for skin in SKINS:
            for state in ('idle','keyboard'):
                with self.subTest(skin=skin,state=state):
                    base=sprite(skin,state,0)
                    pivot,cut,protected,part=isolated_tail(base,skin,state)
                    a=bend_isolated_tail(part,pivot,0,-1,TAIL_MOTION[skin],state)
                    b=bend_isolated_tail(part,pivot,0,1,TAIL_MOTION[skin],state)
                    self.assertTrue(rgba_difference(a,b))
                    x,y=pivot;box=(x-4,y-4,x+5,y+5)
                    self.assertFalse(rgba_difference(a.crop(box),b.crop(box)))

    def test_renderer_tail_only_does_not_move_paws_or_face(self):
        for skin in SKINS:
            for state in ('idle','keyboard','track','peek'):
                with self.subTest(skin=skin,state=state):
                    a=compose_pose(skin,Pose(Point(0,0),state,tail=-.95,tail_tip=-.95),.4)
                    b=compose_pose(skin,Pose(Point(0,0),state,tail=.95,tail_tip=.95),.4)
                    self.assertTrue(rgba_difference(a,b))
                    self.assertFalse(rgba_difference(a.crop((98,25,219,188)),b.crop((98,25,219,188))))

if __name__=='__main__':unittest.main()
