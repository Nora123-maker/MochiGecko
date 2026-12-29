"""Regression tests for the tail fold/seam under extreme crawl turns."""
import unittest
from mochi.skins import SKINS
from mochi.puppet import draw_puppet
from mochi.crawler import draw_crawler
from test_side_anatomy import components

class CrawlTail(unittest.TestCase):
    def test_strong_turn_and_combined_tail_curl_does_not_split(self):
        for skin in SKINS:
            for motion in (0.,1.8):
                for phase in (0.,.25,.50,.75):
                    for direction in (-1.,1.):
                        im=draw_crawler(skin,phase,motion,direction,0.,
                                        -35*direction,35*direction,0.,direction)
                        parts=components(im)
                        self.assertTrue(len(parts)==1 or parts[1]<14,
                                        (skin,motion,phase,direction,parts[:4]))

    def test_side_tail_sweep_does_not_detach_or_move_support_plane(self):
        for skin in SKINS:
            for motion in (0.,1.6):
                for direction in (-1.,1.):
                    for tip in (-1.,1.):
                        im=draw_puppet(skin,.25,motion,direction,0.,0.,tip=tip,
                                       front=35,rear=-35)
                        parts=components(im)
                        self.assertTrue(len(parts)==1 or parts[1]<14,(skin,motion,direction,tip))
                        self.assertLessEqual(im.getbbox()[3],192)
                        self.assertGreater(im.getchannel('A').crop((0,187,384,192)).getextrema()[1],100)
if __name__=='__main__':unittest.main()
