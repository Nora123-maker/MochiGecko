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

    def test_proximal_join_is_locked_beyond_the_stitched_seam(self):
        # Exact pixels in the proximal attachment, not merely its central
        # point. This region includes the crease behind the hind leg.
        from mochi.rig import _locked_tail_mask
        for skin in SKINS:
            for state in ('idle','keyboard'):
                p,_,_,tail=isolated_tail(sprite(skin,state,0),skin,state)
                motion=TAIL_MOTION[skin]
                mask=_locked_tail_mask(p,motion[2])
                # Lock radius must cover the stitched root contour.
                self.assertGreaterEqual(motion[2],20)
                for w,t in ((-1,-1),(-1,1),(1,-1),(1,1)):
                    bent=bend_isolated_tail(tail,p,w,t,motion,state)
                    self.assertFalse(rgba_difference(tail,bent,mask),(skin,state,w,t))

    def test_resting_tail_remains_attached_across_direction_changes(self):
        # Inspect actual compose_pose output, including compact head mesh,
        # tracking/paw and keyboard overlays. Ignore only tiny AA flecks.
        from test_tail_groom import component_areas
        for skin in SKINS:
            steps=(-1,-.5,0,.5,1) if skin=='crested' else (-1,0,1)
            for state in ('idle','keyboard','track','stroke'):
                for w in steps:
                    for t in steps:
                        im=compose_pose(skin,Pose(Point(0,0),state,tail=w,tail_tip=t,look_x=.35,look_y=-.25,reach=.4),.4)
                        areas=component_areas(im.getchannel('A'),90)
                        self.assertGreater(areas[0],8000)
                        self.assertLessEqual(max(areas[1:],default=0),12,(skin,state,w,t,areas[:3]))

    def test_complete_distal_texture_survives_proportions(self):
        # Formerly moving a tail BEFORE the head mesh caused an inward
        # curled tip to be pulled into the cheek (a visibly sliced tip).
        # Compare EVERY visible free-tail pixel outside the static body,
        # including its AA fringe, to the complete independently posed
        # layer. Real occlusion by the body is allowed, a column mask or
        # second head transform isn't.
        from mochi.proportions import compact_head
        for skin in SKINS:
            base=sprite(skin,'idle',0)
            pivot,cut,_,part=isolated_tail(base,skin,'idle')
            body=base.copy()
            body.putalpha(ImageChops.multiply(base.getchannel('A'),ImageChops.invert(cut)))
            body=compact_head(body,skin)
            part=compact_head(part,skin)
            exposed=body.getchannel('A').point(lambda a:255 if a==0 else 0)
            for wag,tip in ((-1,-1),(-1,1),(1,-1),(1,1),(.5,-.5),(-.5,.5)):
                moved=bend_isolated_tail(part,pivot,wag,tip,TAIL_MOTION[skin],'idle')
                mask=ImageChops.multiply(exposed,moved.getchannel('A').point(lambda a:255 if a>0 else 0))
                self.assertIsNotNone(mask.getbbox())
                actual=compose_pose(skin,Pose(Point(0,0),'idle',tail=wag,tail_tip=tip),.4)
                self.assertFalse(rgba_difference(moved,actual,mask),(skin,wag,tip))

    def test_head_turn_does_not_drag_or_stretch_neutral_tail(self):
        from mochi.sprites import front_layers,rigged,idle_action
        from mochi.proportions import compact_head
        from mochi.rig import head_layer
        from PIL import ImageFilter
        for skin in SKINS:
            for st in ('idle','keyboard'):
                _,raw,body,tail=front_layers(skin,st)
                for x,y in ((-1,0),(1,0),(0,-1),(0,1),(-1,1),(1,-1)):
                    # Compare actual rigged output with stationary tail on
                    # all exposed alpha pixels; the turned head may
                    # legitimately hide a few points behind its cheek.
                    foreground=compact_head(head_layer(raw,skin,st,x,y),skin,st)
                    exposed=foreground.getchannel('A').point(lambda a:255 if a==0 else 0)
                    mask=ImageChops.multiply(exposed,tail.getchannel('A').point(lambda a:255 if a else 0))
                    actual=rigged(skin,st,0,0,0,x,y,.25,0,0,0,0,0,0)
                    self.assertFalse(rgba_difference(tail,actual,mask),(skin,st,x,y))
            _,_,body,tail=front_layers(skin)
            # Idle scan includes a larger turn; ignore a narrow envelope
            # surrounding possible moving head occlusion but measure the
            # remaining free tail exactly for twelve actual rendered phases.
            occupied=body.getchannel('A').filter(ImageFilter.MaxFilter(15))
            exposed=ImageChops.invert(occupied.point(lambda a:255 if a else 0))
            mask=ImageChops.multiply(exposed,tail.getchannel('A').point(lambda a:255 if a else 0))
            self.assertIsNotNone(mask.getbbox())
            for j in range(1,12):
                actual=idle_action(skin,'idle_scan',j/12)
                self.assertFalse(rgba_difference(tail,actual,mask),(skin,j))

if __name__=='__main__':unittest.main()
