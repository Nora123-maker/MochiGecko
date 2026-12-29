import unittest
from PIL import ImageChops
from mochi.skins import SKINS
from mochi.puppet import side_offsets,side_foot_track,side_duty,draw_puppet
from mochi.engine import Point,Pose
from mochi.sprites import files,sprite,mixed_action,compose_pose,animation_key
from mochi.tween import maps,tween
from mochi.expression import mouth_bow,MOUTHS

class V12Motion(unittest.TestCase):
    def test_four_crawl_feet_support_in_sequence(self):
        offsets=side_offsets(0.)
        for i in range(200):
            p=i/200.
            lifted=sum((p+x)%1>=side_duty(0.) for x in offsets)
            self.assertLessEqual(lifted,1)
        self.assertEqual(len(set(offsets)),4)
    def test_slow_contact_cancels_motion_and_stays_flat(self):
        a=side_foot_track(.2,.6,0,150,190);b=side_foot_track(.3,.6,0,150,190)
        self.assertAlmostEqual(b[0]-a[0],-30*(384/224)*.1,places=6)
        self.assertEqual(a[1],b[1])
    def test_all_twelve_feeding_keyframes_and_motion_fields(self):
        for s in SKINS:
            fs=files(s,'feed');self.assertEqual(len(fs),12)
            self.assertEqual(len({f.read_bytes() for f in fs}),12)
            for k in range(11):
                self.assertIn(f'{s}/feed/{k}/{k+1}',maps())
                a=sprite(s,'feed',k);b=sprite(s,'feed',k+1)
                im=tween(a,b,s,'feed',k,k+1,.45)
                self.assertNotEqual(a.tobytes(),im.tobytes())
                self.assertNotEqual(b.tobytes(),im.tobytes())
                self.assertGreater(im.getchannel('A').getextrema()[1],230)
                self.assertEqual(tween(a,b,s,'feed',k,k+1,0).tobytes(),a.tobytes())
    def test_feed_frame_time_has_fine_resolution(self):
        for s in SKINS:
            phases=[i/120 for i in range(121)]
            keys=[animation_key(s,Pose(Point(0,0),'feed',phase=p),0) for p in phases]
            self.assertGreater(len(set(keys)),115)
    def test_angry_mouth_changes_only_small_face_region(self):
        for s in SKINS:
            im=sprite(s,'angry',0);q=mouth_bow(im,s,1.7);cx,cy=MOUTHS[s]
            diff=ImageChops.difference(im,q)
            bounds=None
            for c in diff.split():
                b=c.getbbox()
                if b:
                    self.assertGreaterEqual(b[0],cx-14);self.assertLessEqual(b[2],cx+14)
                    self.assertGreaterEqual(b[1],cy-8);self.assertLessEqual(b[3],cy+8)
                    bounds=b
            self.assertIsNotNone(bounds)
            a=compose_pose(s,Pose(Point(0,0),'angry',phase=.10),.60)
            b=compose_pose(s,Pose(Point(0,0),'angry',phase=.18),1.08)
            self.assertNotEqual(a.tobytes(),b.tobytes())
    def test_side_render_never_repositions_entire_body_to_floor(self):
        for s in SKINS:
            # Stable head socket and fixed support plane across crawl phases.
            for i in range(16):
                im=draw_puppet(s,i/16,.85,.2,0,0,tip=.3)
                self.assertLessEqual(im.getbbox()[3],192)
