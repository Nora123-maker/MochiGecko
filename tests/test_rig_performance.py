"""Exact rendering equivalence for bounded local rig caches and ROI."""
import unittest
from mochi.sprites import sprite, SKINS, _tail_output_mask
from mochi.rig import (head_layer,tail_layer,connected_tail_cut,
                       _connected_tail_cut,TAILS)
from mochi.proportions import compact_head, compact_head_right
from PIL import Image, ImageDraw


class RigPerformance(unittest.TestCase):
    def test_right_head_transform_composites_byte_identically(self):
        for skin in SKINS:
            for state in ('idle','keyboard'):
                base=sprite(skin,state,0)
                for x,y,tail,tip in ((-.8,.6,.6,-.4),(.5,-.3,-.5,.2)):
                    im=head_layer(base,skin,state,x,y)
                    moved=tail_layer(im,skin,state,tail,tip)
                    fixed=compact_head(im,skin,state)
                    full=compact_head(moved,skin,state)
                    roi=compact_head_right(moved,skin,state)
                    self.assertEqual(full.crop((220,0,384,384)).tobytes(),
                                     roi.crop((220,0,384,384)).tobytes())
                    self.assertEqual(Image.composite(full,fixed,_tail_output_mask()).tobytes(),
                                     Image.composite(roi,fixed,_tail_output_mask()).tobytes())
    def test_face_alpha_does_not_invalidate_tail_cut_cache(self):
        for skin in SKINS:
            pivot,poly=TAILS[(skin,'idle')]
            im=sprite(skin,'idle',0).getchannel('A')
            _connected_tail_cut.cache_clear()
            a=connected_tail_cut(im.tobytes(),tuple(poly),1)
            # Change face silhouette well outside traced tail.
            changed=im.copy()
            ImageDraw.Draw(changed).rectangle((100,40,165,75),fill=0)
            b=connected_tail_cut(changed.tobytes(),tuple(poly),1)
            self.assertEqual(a.tobytes(),b.tobytes())
            self.assertEqual(_connected_tail_cut.cache_info().misses,1)
            self.assertEqual(_connected_tail_cut.cache_info().hits,1)
