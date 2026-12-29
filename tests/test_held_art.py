"""Held articulation, continuous tail socket, local spiral and recoverability."""
import unittest
from PIL import Image,ImageChops,ImageDraw
from mochi.held_pet import held_pet,dizzy_pet,held_anchor,suspended_geometry,spiral_eye,_head
from mochi.sprites import sprite
from mochi.proportions import compact_head
from mochi.skins import SKINS

class HeldArt(unittest.TestCase):
    def test_endpoints_exact_neutral(self):
        for skin in SKINS:
            neutral=compact_head(sprite(skin,'idle',0),skin)
            self.assertEqual(held_pet(skin,0,.7,-.5,.3,1,1.,-.5).tobytes(),neutral.tobytes(),skin)
            self.assertEqual(dizzy_pet(skin,0).tobytes(),neutral.tobytes(),skin)
            self.assertEqual(dizzy_pet(skin,1).tobytes(),neutral.tobytes(),skin)

    def test_fixed_grip_and_real_dangle(self):
        for skin in SKINS:
            base=held_pet(skin,0,0,0,0,0)
            held=held_pet(skin,1,0,0,.2,0,.8,0)
            cx,cy=held_anchor(skin)
            box=(cx-5,cy-36,cx+5,cy-27)
            self.assertEqual(base.crop(box).tobytes(),held.crop(box).tobytes(),skin)
            hard=lambda im:im.getchannel('A').point(lambda a:255 if a>128 else 0).crop((115,120,235,255)).getbbox()
            # Natural articulation, not the old requirement to stretch
            # all bodies equally. The feet really move from seated height.
            self.assertNotEqual(hard(held)[3],hard(base)[3],skin)
            self.assertEqual(held.size,(384,384))

    def test_independent_upper_and_lower_joints(self):
        for skin in SKINS:
            _,_,_,a=suspended_geometry(skin,1,0,.07,1,0)
            _,_,_,b=suspended_geometry(skin,1,0,.30,1,0)
            # Foreleg/hind leg angular controls differ left/right; lower
            # joints do not follow the exact same movement as upper joints.
            for aa,bb in zip(a,b):
                self.assertNotEqual((aa[2],aa[3],aa[5],aa[6]),(bb[2],bb[3],bb[5],bb[6]),skin)
                self.assertNotEqual(aa[2]-bb[2],aa[3]-bb[3],skin)
                self.assertNotEqual(aa[5]-bb[5],aa[6]-bb[6],skin)
            self.assertNotEqual(a[0][2],-a[1][2],skin)
            x=held_pet(skin,1,.2,0,.1,0,0,0)
            y=held_pet(skin,1,.2,0,.1,0,1,0)
            self.assertNotEqual(x.crop((100,140,245,240)).tobytes(),y.crop((100,140,245,240)).tobytes(),skin)

    def test_tail_only_does_not_change_eyes_or_grip(self):
        for skin in SKINS:
            c=held_pet(skin,1,.5,-1,.4,0,.9,-.5)
            d=held_pet(skin,1,.5,1,.4,0,.9,-.5)
            self.assertEqual(c.crop((115,30,215,120)).tobytes(),d.crop((115,30,215,120)).tobytes(),skin)
            self.assertNotEqual(c.tobytes(),d.tobytes(),skin)

    def test_tail_head_and_limbs_stay_connected_at_extreme_motion(self):
        # A one-pixel antialias dilation permits edge-to-edge fuzzy felt
        # sockets. Any real detached tail/limb is still a large island.
        from PIL import ImageFilter
        for skin in SKINS:
            for sway in (-1,1):
                for tail in (-1,1):
                    for bounce in (-1,1):
                        for phase in (0,.22,.52,.76):
                            im=held_pet(skin,1,sway,tail,phase,0,1,bounce)
                            hard=im.getchannel('A').point(lambda v:255 if v>80 else 0).filter(ImageFilter.MaxFilter(3))
                            bb=hard.getbbox()
                            hard=hard.crop(bb)
                            px=hard.load()
                            seed=next((x,y) for y in range(hard.height) for x in range(hard.width) if px[x,y]==255)
                            ImageDraw.floodfill(hard,seed,127)
                            self.assertLessEqual(hard.histogram()[255],6,(skin,sway,tail,bounce,phase))

    def test_dizzy_spiral_rotates_inside_iris_and_recovers(self):
        for skin in SKINS:
            base=sprite(skin,'idle',0)
            x=spiral_eye(base,skin,.25,1)
            y=spiral_eye(base,skin,.45,1)
            self.assertNotEqual(x.tobytes(),y.tobytes(),skin)
            cx,cy=held_anchor(skin)
            # Forehead stays the original texture and silhouette.
            self.assertEqual(x.crop((cx-5,cy-42,cx+5,cy-35)).tobytes(),base.crop((cx-5,cy-42,cx+5,cy-35)).tobytes(),skin)
            a=dizzy_pet(skin,.25);b=dizzy_pet(skin,.56)
            self.assertNotEqual(a.tobytes(),dizzy_pet(skin,0).tobytes(),skin)
            self.assertNotEqual(a.tobytes(),b.tobytes(),skin)
            self.assertEqual(dizzy_pet(skin,1).tobytes(),dizzy_pet(skin,0).tobytes(),skin)

    def test_held_dizzy_preserves_articulated_lower_body_and_orbits(self):
        for skin in SKINS:
            values=(1.,.45,-.32,.28,0.,.8,-.2)
            normal=held_pet(skin,*values)
            a=held_pet(skin,*values,dizziness=(.24,1.))
            b=held_pet(skin,*values,dizziness=(.47,1.))
            self.assertNotEqual(normal.tobytes(),a.tobytes(),skin)
            self.assertNotEqual(a.tobytes(),b.tobytes(),skin)
            # Independently articulated lower limbs and tail are untouched
            # by dizzy pupils or orbiting stars near the original head.
            self.assertEqual(normal.crop((0,150,384,384)).tobytes(),
                             a.crop((0,150,384,384)).tobytes(),skin)
            self.assertEqual(normal.crop((0,150,384,384)).tobytes(),
                             b.crop((0,150,384,384)).tobytes(),skin)
            # Zero-lift endpoint of settling is the exact continuing seated
            # dizzy art, rather than a frame with suddenly clear eyes.
            final=held_pet(skin,0.,0.,0.,.28,0.,0.,0.,dizziness=(.6,1.))
            seated=dizzy_pet(skin,0.,dizziness=(.6,1.))
            self.assertEqual(final.tobytes(),seated.tobytes(),skin)
            self.assertNotEqual(seated.tobytes(),dizzy_pet(skin,0.).tobytes(),skin)

if __name__=='__main__':unittest.main()
