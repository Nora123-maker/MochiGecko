"""Crawl width never follows stride/reach, and all original joints stay attached."""
import unittest
from PIL import Image, ImageDraw
from mochi.puppet import projected_bone,draw_puppet,crawl_girth
from mochi.crawler import draw_crawler
from mochi.skins import SKINS
from test_side_anatomy import components

class CrawlGirth(unittest.TestCase):
    def test_axis_reach_does_not_enlarge_transverse_width(self):
        tex=Image.new('RGBA',(40,80))
        ImageDraw.Draw(tex).rectangle((9,10,30,70),fill=(100,150,200,255))
        widths=[]
        for reach in (20,40,60,80):
            im=Image.new('RGBA',(384,384))
            projected_bone(im,tex,(.5,.25),(.5,.75),(190,100),(190,100+reach),.75)
            box=im.getchannel('A').point(lambda a:255 if a>112 else 0).getbbox()
            widths.append(box[2]-box[0])
            # Original socket centre is always mapped to target centre.
            self.assertGreater(im.getpixel((190,100))[3],180)
            self.assertGreater(im.getpixel((190,100+reach))[3],180)
        self.assertLessEqual(max(widths)-min(widths),1)
        self.assertLess(max(widths),22)

    def test_crawl_calibration_preserves_slender_forearm(self):
        for far in (False,True):
            self.assertLess(crawl_girth('front',True,far),crawl_girth('hind',True,far))
            self.assertLess(crawl_girth('front',True,far),1)

    def test_live_joint_connectivity_in_both_crawls(self):
        for skin in SKINS:
            for p in range(8):
                for im in (draw_puppet(skin,p/8,1.8,.8,0,0,tip=.5,front=20,rear=-15),
                           draw_crawler(skin,p/8,1.8,.8,0,20,-15,0,.5)):
                    cs=components(im)
                    self.assertGreater(cs[0],1000)
                    self.assertTrue(len(cs)==1 or cs[1]<14,(skin,p,cs[:4]))

if __name__=='__main__':unittest.main()
