"""Run with PYTHONPATH=. python3 art/idle-v17/test_tail_groom.py"""
import unittest
from PIL import Image
from collections import deque
from mochi.sprites import sprite,SKINS
from mochi.proportions import compact_head
from mochi.tail_groom import tail_groom,DURATION

def component_areas(alpha,threshold=100):
    # Dependency-free four-neighbor opacity connectivity on the rendered
    # alpha silhouette, scoped to the actual visible bounding box.
    b=alpha.getbbox()
    if not b:return []
    im=alpha.crop(b)
    w,h=im.size;a=bytearray(im.tobytes())
    seen=bytearray(w*h);areas=[]
    for i,v in enumerate(a):
        if v<=threshold or seen[i]:continue
        seen[i]=1;q=deque([i]);count=0
        while q:
            j=q.popleft();count+=1;x=j%w;y=j//w
            for k in ((j-1 if x else -1),(j+1 if x<w-1 else -1),(j-w if y else -1),(j+w if y<h-1 else -1)):
                if k>=0 and not seen[k] and a[k]>threshold:seen[k]=1;q.append(k)
        areas.append(count)
    return sorted(areas,reverse=True)

class TailGroomTests(unittest.TestCase):
    def test_exact_compact_neutral_endpoints(self):
        for skin in SKINS:
            im=compact_head(sprite(skin,'idle',0),skin)
            self.assertEqual(tail_groom(skin,0).tobytes(),im.tobytes())
            self.assertEqual(tail_groom(skin,1).tobytes(),im.tobytes())

    def test_groom_keeps_an_attached_whole_character(self):
        for skin in SKINS:
            for i in range(21):
                p=i/20;im=tail_groom(skin,p)
                self.assertEqual(im.size,(384,384))
                self.assertEqual(im.mode,'RGBA')
                parts=component_areas(im.getchannel('A'))
                self.assertGreater(parts[0],8000)
                self.assertLessEqual(max(parts[1:],default=0),12,(skin,p,parts[:3]))
    def test_phase_changes_visible_action(self):
        for skin in SKINS:
            self.assertNotEqual(tail_groom(skin,.20).tobytes(),tail_groom(skin,.49).tobytes())
            self.assertNotEqual(tail_groom(skin,.49).tobytes(),tail_groom(skin,.92).tobytes())
        self.assertTrue(2.0<DURATION<3.1)

if __name__=='__main__':unittest.main()
