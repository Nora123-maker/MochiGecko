"""Eased in-between tests: no hard frame cuts at authored action boundaries."""
import unittest
from PIL import Image,ImageChops
from mochi.sprites import blend_rgba,mixed_action,timeline_mix,visual_family,SKINS
from mochi.engine import Pose,Point

class SmoothTransitions(unittest.TestCase):
    def test_premultiplied_blend_keeps_color_at_transparent_edge(self):
        a=Image.new('RGBA',(1,1),(240,120,50,255))
        b=Image.new('RGBA',(1,1),(0,0,0,0))
        q=blend_rgba(a,b,.5).getpixel((0,0))
        self.assertGreater(q[0],230);self.assertLess(q[3],140)
        self.assertEqual(blend_rgba(a,b,0).tobytes(),a.tobytes())
        self.assertEqual(blend_rgba(a,b,1).tobytes(),b.tobytes())
    def test_every_species_has_intermediate_frames(self):
        for skin in SKINS:
            for state,boundary in (('feed',1/11),('affection',.31),('hunt',.49),('wave',.15),('angry',.65)):
                a=mixed_action(skin,state,boundary-.02)
                b=mixed_action(skin,state,boundary)
                c=mixed_action(skin,state,boundary+.02)
                self.assertNotEqual(a.tobytes(),b.tobytes(),(skin,state))
                self.assertNotEqual(b.tobytes(),c.tobytes(),(skin,state))
    def test_steady_state_rigs_do_not_retrigger_a_transition(self):
        p=Point(0,0)
        self.assertEqual(visual_family(Pose(p,'track')),visual_family(Pose(p,'idle')))
        self.assertEqual(visual_family(Pose(p,'walk',ledge='window',profile=True)),
                         visual_family(Pose(p,'idle',ledge='window',profile=True)))
        self.assertNotEqual(visual_family(Pose(p,'walk',ledge='window',profile=True)),
                            visual_family(Pose(p,'walk',profile=True)))
