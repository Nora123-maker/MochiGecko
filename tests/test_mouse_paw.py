"""Mouse-specific reaching paw must never regress ordinary typing."""
import math
import unittest
from PIL import Image
from mochi.key_paw import arm_joints,key_targets,_draw_arm,_resolved,_lean,split_key_paws,_toe,_mouse_arm_active,rest_targets
from mochi.key_feedback import MOUSE_ANCHOR,PawMotion
from mochi.sprites import compose_pose,sprite
from mochi.engine import Pose,Point
from mochi.proportions import compact_head
from mochi.skins import SKINS
from test_key_paw import components

class MousePawTests(unittest.TestCase):
    def test_actual_mouse_contacts_natural_wrist_and_joined_parts(self):
        for skin in SKINS:
            image=compact_head(sprite(skin,'keyboard',0),skin,'keyboard')
            for ox in (-9.,0.,9.):
                for oy in (-6.,0.,6.):
                    for buttons in ((),('LMB',),('RMB',),('MMB',)):
                        for codes in ((),(36,)):
                            mouse=(MOUSE_ANCHOR[0]+ox,MOUSE_ANCHOR[1]+oy)
                            goals=_resolved(skin,codes,mouse,buttons,None)
                            lean=_lean(skin,goals);q=goals[1]
                            root,elbow,wrist,contact,angle=arm_joints(skin,1,q,lean,True)
                            self.assertLess(math.hypot(q[0]-contact[0],q[1]-contact[1]),.001)
                            self.assertTrue(_mouse_arm_active(skin,1,q,True))
                            # The wrist and toe now follow the same root-to-contact ray.
                            ux,uy=q[0]-root[0],q[1]-root[1]
                            vx,vy=q[0]-wrist[0],q[1]-wrist[1]
                            wx,wy=wrist[0]-root[0],wrist[1]-root[1]
                            self.assertGreater(vx*wx+vy*wy,0,(skin,q))
                            self.assertLess(abs(ux*vy-uy*vx),.001,(skin,q))
                            self.assertAlmostEqual(elbow[0],root[0]+.45*ux)
                            self.assertAlmostEqual(elbow[1],root[1]+.45*uy)
                            arm=_draw_arm(skin,1,q,lean,True)
                            x,y=map(round,q)
                            self.assertGreater(arm.getchannel('A').crop((x-2,y-2,x+3,y+3)).getextrema()[1],96)
                            self.assertTrue(all(n<=3 for n in components(arm)[1:]))
                            body,arms=split_key_paws(image,skin,codes,mouse,buttons)
                            body.alpha_composite(arms)
                            self.assertTrue(all(n<=3 for n in components(body)[1:]))
                            final=compose_pose(skin,Pose(Point(0,0),'keyboard'),0,
                                               keyboard_codes=codes,mouse_buttons=buttons,mouse_target=mouse)
                            self.assertGreater(final.getchannel('A').getpixel((x,y)),96)
                            self.assertGreater(final.getbbox()[0],0)
                            self.assertLess(final.getbbox()[2],384)
    def test_exact_approved_static_endpoints_and_reach_release(self):
        for skin in SKINS:
            pose=Pose(Point(0,0),'keyboard')
            keys=(36,);buttons=('LMB',)
            old=compose_pose(skin,pose,0,keyboard_codes=keys)
            self.assertEqual(old.tobytes(),compose_pose(skin,pose,0,keyboard_codes=keys,mouse_mix=0.).tobytes())
            old=compose_pose(skin,pose,0,keyboard_codes=keys,mouse_buttons=buttons,mouse_target=MOUSE_ANCHOR)
            self.assertEqual(old.tobytes(),compose_pose(skin,pose,0,keyboard_codes=keys,mouse_buttons=buttons,mouse_target=MOUSE_ANCHOR,mouse_mix=1.).tobytes())
            motion=PawMotion();rest=rest_targets(skin)
            # Real app interpolation; release the mouse while the other
            # physical key remains held. No new key or mouse click is invented.
            for i in range(24):
                active=i<12;button=buttons if active else ();mouse=MOUSE_ANCHOR if active else None
                desired=key_targets(keys,mouse,button)
                q=motion.seek(skin,desired,rest,1+i*.02,mouse=active)
                im=compose_pose(skin,pose,0,keyboard_codes=keys,mouse_buttons=button,
                                mouse_target=mouse,paw_targets=q,mouse_mix=motion.mouse_mix)
                self.assertGreater(im.getchannel('A').getpixel(tuple(map(round,q[0]))),96)
                body,arms=split_key_paws(compact_head(sprite(skin,'keyboard',0),skin,'keyboard'),skin,keys,mouse,button,q,mouse_mix=motion.mouse_mix)
                body.alpha_composite(arms)
                self.assertTrue(all(n<=3 for n in components(body)[1:]),(skin,i))
            self.assertEqual(motion.mouse_mix,0.)
if __name__=='__main__':unittest.main()
