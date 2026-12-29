"""Physical end-effectors stay on exact keycaps and remain connected."""
import math
import unittest
from PIL import Image
from mochi.key_paw import (key_targets,rest_targets,arm_joints,target_paws,
                           _draw_arm,_resolved,_lean,seated_body,split_key_paws)
from mochi.key_feedback import keycap_boxes,keyboard_board,PawMotion,MOUSE_ANCHOR
from mochi.sprites import sprite
from mochi.proportions import compact_head

SKINS=('leopard','fat_tail','crested','gargoyle','giant')
def distance(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])
def center(box):return ((box[0]+box[2])*.5,(box[1]+box[3])*.5)
def components(im):
    a=im.getchannel('A');box=a.getbbox();pix=a.load()
    points={(x,y) for y in range(box[1],box[3]) for x in range(box[0],box[2]) if pix[x,y]>96}
    sizes=[]
    while points:
        stack=[points.pop()];n=1
        while stack:
            x,y=stack.pop()
            for dx in (-1,0,1):
                for dy in (-1,0,1):
                    q=(x+dx,y+dy)
                    if q in points:points.remove(q);stack.append(q);n+=1
        sizes.append(n)
    return sorted(sizes,reverse=True)

class PhysicalPawTests(unittest.TestCase):
    def test_exact_main_keycaps_and_chord(self):
        boxes=keycap_boxes()
        self.assertEqual(key_targets((0,)),(None,center(boxes[0])))
        self.assertEqual(key_targets((36,)),(center(boxes[36]),None))
        self.assertEqual(key_targets((0,36)),(center(boxes[36]),center(boxes[0])))
        # Modifier on a separate side still has a real location.
        self.assertEqual(key_targets((56,36)),(center(boxes[36]),center(boxes[56])))
        mouse=key_targets((),MOUSE_ANCHOR,('LMB',))[1]
        self.assertEqual(key_targets((36,),MOUSE_ANCHOR,('LMB',)),(center(boxes[36]),mouse))
        self.assertEqual(key_targets((0,),MOUSE_ANCHOR,('LMB',)),(None,mouse))
        # AUX physical input targets the actual AUX cap, not an invented key.
        self.assertEqual(key_targets((65,)),((146.,203.75),None))
    def test_every_skin_every_cap_contact_and_attached_limb(self):
        for skin in SKINS:
            for code in keycap_boxes():
                goals=_resolved(skin,(code,),None,(),None);lean=_lean(skin,goals)
                for side,q in enumerate(goals):
                    if q==rest_targets(skin)[side]:continue
                    with self.subTest(skin=skin,code=code):
                        root,elbow,ankle,contact,pitch=arm_joints(skin,side,q,lean)
                        self.assertLess(distance(q,contact),.01)
                        im=_draw_arm(skin,side,q,lean);x,y=map(round,q)
                        self.assertGreater(im.getchannel('A').crop((x-2,y-2,x+3,y+3)).getextrema()[1],96)
                        self.assertFalse([n for n in components(im)[1:] if n>2])
    def test_mouse_buttons_contact_real_cap_centers(self):
        for skin in SKINS:
            for buttons,delta in [(('LMB',),(-4.05,12.5)),(('RMB',),(4.05,12.5)),(('MMB',),(0,11.75))]:
                mouse=MOUSE_ANCHOR;q=(mouse[0]+delta[0],mouse[1]+delta[1])
                self.assertEqual(key_targets((),mouse,buttons),(None,q))
                targets=_resolved(skin,(),mouse,buttons,None);lean=_lean(skin,targets)
                self.assertLess(distance(arm_joints(skin,1,q,lean)[3],q),.01)
    def test_compact_board_and_viewer_facing_mouse(self):
        boxes=keycap_boxes()
        width=max(b[2] for b in boxes.values())-min(b[0] for b in boxes.values())
        self.assertLess(width,148)
        self.assertLess(max(b[3] for b in boxes.values()),211)
        for skin in SKINS:
            board=keyboard_board(skin,buttons=('LMB',),mouse_target=MOUSE_ANCHOR)
            mouse=key_targets((),MOUSE_ANCHOR,('LMB',))[1]
            self.assertGreater(mouse[1],MOUSE_ANCHOR[1])
            # Lit button color at the actual computed contact location
            # rather than a phantom button at the old top-facing position.
            px,py=map(round,mouse)
            colors=[board.getpixel((x,y)) for y in range(py-3,py+4) for x in range(px-3,px+4)]
            self.assertTrue(any(r>210 and 75<g<190 and b<115 and a>220 for r,g,b,a in colors))
            goals=_resolved(skin,(36,),MOUSE_ANCHOR,('LMB',),None);lean=_lean(skin,goals)
            for side,q in enumerate(goals):
                root,elbow,ankle,contact,pitch=arm_joints(skin,side,q,lean)
                self.assertLess(distance(contact,q),.01)
                self.assertLess(distance(root,q),85.)
    def test_held_key_stable_and_switch_paws(self):
        skin='leopard';m=PawMotion();rest=rest_targets(skin);a=key_targets((0,));enter=key_targets((36,))
        first=m.seek(skin,a,rest,1.)
        second=m.seek(skin,a,rest,1.02)
        self.assertLess(distance(second[1],a[1]),distance(first[1],a[1]))
        for k in range(20):held=m.seek(skin,a,rest,1.04+k*.022)
        self.assertEqual(held[1],tuple(round(x,1) for x in a[1]))
        held2=m.seek(skin,a,rest,1.6);self.assertEqual(held,held2)
        during=m.seek(skin,enter,rest,1.622)
        self.assertGreater(distance(during[1],a[1]),0.)
        self.assertLess(distance(during[1],rest[1]),distance(a[1],rest[1]))
        self.assertGreater(distance(during[0],rest[0]),0.)
        self.assertLess(distance(during[0],enter[0]),distance(rest[0],enter[0]))
    def test_rendering_fixed_held_geometry_does_not_randomly_change(self):
        for skin in SKINS:
            im=compact_head(sprite(skin,'keyboard',0),skin,'keyboard')
            codes=(0,36);board=keyboard_board(skin,codes)
            a=target_paws(im,skin,codes,t=0.,board=board)
            b=target_paws(im,skin,codes,t=20.,board=board)
            self.assertEqual(a.tobytes(),b.tobytes())
            self.assertEqual(a.size,(384,384))
    def test_seated_matte_preserves_native_upper_and_outer_fur(self):
        for skin in SKINS:
            source=compact_head(sprite(skin,'keyboard',0),skin,'keyboard')
            body=seated_body(source,skin)
            # No common hard horizontal crop across the side/tail.
            self.assertEqual(body.crop((0,0,384,145)).tobytes(),
                             source.crop((0,0,384,145)).tobytes())
            self.assertEqual(body.crop((260,145,384,180)).tobytes(),
                             source.crop((260,145,384,180)).tobytes())
            # All old keyboard/prop pixels under the rear toes are gone.
            self.assertLessEqual(body.getchannel('A').crop((0,185,384,384)).getextrema()[1],2)
            self.assertEqual(len(components(body)),1)
    def test_seated_reach_transitions_stay_joined(self):
        for skin in SKINS:
            image=compact_head(sprite(skin,'keyboard',0),skin,'keyboard')
            start=rest_targets(skin);finish=key_targets((36,),MOUSE_ANCHOR,('RMB',))
            for k in range(11):
                p=k/10.
                positions=tuple(tuple(a+(b-a)*p for a,b in zip(start[i],finish[i])) for i in (0,1))
                body,arms=split_key_paws(image,skin,(36,),MOUSE_ANCHOR,('RMB',),positions)
                body.alpha_composite(arms)
                self.assertFalse([n for n in components(body)[1:] if n>3])
if __name__=='__main__':unittest.main()
