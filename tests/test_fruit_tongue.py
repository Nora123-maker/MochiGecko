"""Fruit tongue leaves the center lip and contacts the floor-level puree."""
import unittest
from unittest.mock import patch
from PIL import ImageChops
from mochi.actions import act,FRUIT_MOUTH,fruit_tongue
from mochi.sprites import compose_pose
from mochi.engine import Pose,Point

class FruitTongue(unittest.TestCase):
    def test_center_contact_at_both_licks(self):
        for skin,(cx,cy) in FRUIT_MOUTH.items():
            for p in (.37,.40,.57,.61):
                with self.subTest(skin=skin,phase=p),patch('mochi.actions.fruit_tongue',wraps=fruit_tongue) as tongue:
                    image=act(skin,'feed',p,compact=True)
                    body,start,puree,amount=tongue.call_args.args
                    self.assertAlmostEqual(start[0],cx)
                    self.assertLessEqual(abs(start[0]-puree[0]),1)
                    self.assertGreater(puree[1]-start[1],8)
                    self.assertLess(puree[1]-start[1],22)
                    self.assertAlmostEqual(amount,1)
                    # Measured smile arch in the neutral compact artwork
                    # precedes the lower lip opening, never the nose.
                    arch={'crested':109.,'gargoyle':102.5,'giant':104.}[skin]
                    self.assertGreater(cy,arch)
                    upper=(0,0,image.width,int(start[1]-5))
                    self.assertEqual(image.crop(upper).tobytes(),body.crop(upper).tobytes())
                    x,y=map(round,puree)
                    def touches(xx,yy):
                        r,g,b,a=image.getpixel((xx,yy))
                        old=body.getpixel((xx,yy))
                        return old[0]>180 and old[2]<100 and r>g and b>100 and a>240 and (r,g,b,a)!=old
                    self.assertTrue(any(touches(xx,yy) for xx in range(x-3,x+4)
                                        for yy in range(y-3,y+2)))
    def test_no_tongue_between_licks(self):
        for skin in FRUIT_MOUTH:
            for p in (.25,.49,.70):
                with patch('mochi.actions.fruit_tongue',wraps=fruit_tongue) as tongue:
                    im=act(skin,'feed',p,compact=True)
                    body,_,_,amount=tongue.call_args.args
                    self.assertLess(amount,.025)
                    self.assertIsNone(ImageChops.difference(im,body).getbbox())
    def test_actual_runtime_pose_changes_during_lick(self):
        for skin in FRUIT_MOUTH:
            a=compose_pose(skin,Pose(Point(0,0),'feed',phase=.25),0)
            b=compose_pose(skin,Pose(Point(0,0),'feed',phase=.37),0)
            self.assertNotEqual(a.tobytes(),b.tobytes())

    def test_lap_is_continuous_and_closed_between(self):
        for skin in FRUIT_MOUTH:
            prior=None
            for tick in range(50,132):
                phase=tick/180.
                with patch('mochi.actions.fruit_tongue',wraps=fruit_tongue) as tongue:
                    im=act(skin,'feed',phase,compact=True)
                    body,start,puree,amount=tongue.call_args.args
                x,y=map(round,start)
                self.assertEqual(im.crop((0,0,384,y-5)).tobytes(),body.crop((0,0,384,y-5)).tobytes())
                if amount<.025:
                    self.assertEqual(im.tobytes(),body.tobytes());prior=None
                elif amount>.12:
                    pink=[]
                    for yy in range(y-3,round(puree[1])+3):
                        for xx in range(x-10,x+11):
                            r,g,b,a=im.getpixel((xx,yy));old=body.getpixel((xx,yy))
                            if r>g+22 and b>100 and sum(abs(c-d) for c,d in zip((r,g,b,a),old))>22:
                                pink.append(yy)
                    self.assertTrue(pink,(skin,phase,amount))
                    end=max(pink)
                    expected=start[1]-1.5+(puree[1]-start[1]+1.5)*amount
                    self.assertLessEqual(abs(end-expected),3.8,(skin,phase,end,expected))
                    if prior is not None:self.assertLessEqual(abs(end-prior),5,(skin,phase))
                    prior=end
                else:prior=None
