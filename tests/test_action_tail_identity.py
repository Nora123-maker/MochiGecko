"""Front actions never re-run a moving head transform on the posed tail."""
import unittest
from unittest.mock import patch
from math import sin,pi
from PIL import Image,ImageDraw,ImageChops
from mochi import sprites
from mochi.actions import act,pulse
from mochi.rig import bend_isolated_tail,TAIL_MOTION

class ActionTailIdentity(unittest.TestCase):
    def test_each_visible_tail_pixel_matches_independent_pose(self):
        # Feed, hunt, and affection all move their heads by distinct offsets.
        # Observe the exact independent body/part inputs to the compositor,
        # then compare the exposed pixels to an independently posed tail.
        actual_compositor=sprites.front_compose
        for skin in sprites.SKINS:
            pivot,_,_,neutral=sprites.front_layers(skin)
            for state in ('feed','hunt','affection'):
                for p in (.17,.3,.51,.72,.85):
                    with self.subTest(skin=skin,state=state,p=p):
                        swing=pulse(p,0,.10,.82,1.)*.32*sin(p*4*pi)
                        tip=.32*sin(p*5*pi)*pulse(p,0,.1,.82,1)
                        expected=bend_isolated_tail(neutral,pivot,swing,tip,TAIL_MOTION[skin],'idle')
                        with patch('mochi.sprites.front_compose',wraps=actual_compositor) as compose:
                            image=act(skin,state,p,compact=True)
                            body,part=compose.call_args.args
                        self.assertEqual(part.tobytes(),expected.tobytes())
                        exposed=body.getchannel('A').point(lambda a:255 if a==0 else 0)
                        mask=ImageChops.multiply(exposed,expected.getchannel('A').point(lambda a:255 if a else 0))
                        # Feed prop/tongue is elsewhere; restrict to the distal
                        # region right of the face so food occlusion is allowed.
                        distal=Image.new('L',image.size);ImageDraw.Draw(distal).rectangle((245,0,383,158),fill=255)
                        mask=ImageChops.multiply(mask,distal)
                        self.assertIsNotNone(mask.getbbox())
                        for channel in ImageChops.difference(image,expected).split():
                            self.assertIsNone(ImageChops.multiply(channel,mask).getbbox())
    def test_endpoints_keep_neutral_texture(self):
        for skin in sprites.SKINS:
            from mochi.proportions import compact_head
            base=compact_head(sprites.sprite(skin,'idle',0),skin)
            for state in ('feed','affection','hunt'):
                for p in (0,1):self.assertEqual(act(skin,state,p,compact=True).tobytes(),base.tobytes())

if __name__=='__main__':unittest.main()
