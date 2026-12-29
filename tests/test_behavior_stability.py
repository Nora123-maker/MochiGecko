"""Cross-platform regression checks for user-visible interaction/state bugs."""
import math
import random
import unittest
from mochi.engine import Gecko, Mode, Point, Pose, Rect, RoundedPath, visible_exterior


class BehaviorStability(unittest.TestCase):
    def setUp(self):
        self.screen = Rect(0, 0, 1440, 900)
        self.window = Rect(300, 200, 600, 400)
        self.g = Gecko(self.screen, seed=20)

    def test_drag_clears_inflight_turn_portal_target_and_typing(self):
        g=self.g
        g.set_mode(Mode.ROAM)
        # An interrupted path end U-turn was retained by drag() in v0.10.
        path=visible_exterior(Rect(650,-120,950,760),self.screen,g.pose.point)
        g.path=path;g.progress=path.length-1;g.direction=1
        g._advance_path(10)
        self.assertIsNotNone(g.turn_curve)
        g._start_portal(Point(1000,700),180)
        # Artificial typing event while physically dragging must not queue a
        # keyboard pose that jumps the pet away after release.
        g.drag(Point(410,330));g.keypress();g.release(set_home=True)
        self.assertIsNone(g.turn_curve)
        self.assertIsNone(g.join_curve)
        self.assertIsNone(g.portal_target)
        self.assertIsNone(g.free_target)
        for _ in range(20):
            p=g.update(.05,125,self.window)
            self.assertEqual(p.point,Point(410,330))
            self.assertEqual(p.opacity,1.)
        self.assertEqual(g.home(),Point(410,330))

    def test_pause_mid_portal_remains_visible(self):
        g=self.g
        g.pose=Pose(Point(500,400),'walk',angle=90,profile=True,ledge='window')
        g._start_portal()
        p=g.update(.08,0,self.window)
        self.assertLess(p.opacity,1)
        self.assertEqual(p.ledge,'window')
        self.assertTrue(p.profile)
        g.set_mode(Mode.PAUSE)
        p=g.update(.1,0,self.window)
        self.assertEqual(p.opacity,1)
        self.assertEqual(p.scale,1.)
        self.assertIsNone(g.portal_target)

    def test_display_change_during_fullscreen_cannot_reuse_old_offscreen_pose(self):
        g=self.g
        g.pose=Pose(Point(1300,800),'walk',profile=True)
        g.update(.03,30,self.window,fullscreen=True)
        new=Rect(-1200,0,1200,700)
        g.set_screen(new)
        for _ in range(8):
            p=g.update(.05,30,self.window,fullscreen=True)
            self.assertTrue(new.contains(p.point))
        for _ in range(10):
            p=g.update(.05,0,self.window,fullscreen=False)
            self.assertTrue(new.contains(p.point))
        self.assertEqual(p.opacity,1.)

    def test_screen_ledge_angle_does_not_flip_if_cursor_holds(self):
        g=self.g
        g.set_mode(Mode.ROAM)
        g.free_roam=True;g.free_since=-42.;g.screen_edge=True
        g.path=RoundedPath(self.screen.inset(41),radius=40)
        g.progress=g.path.nearest(Point(420,41));q,a=g.path.at(g.progress)
        g.pose=Pose(q,'walk',a+180,flip=True,profile=True,ledge='screen')
        g.attached=True;g.hover_until=10.
        # Assert the screen reversal is derived once from the raw path, even
        # when the engine returns the held pose in consecutive updates.
        for _ in range(12):
            p=g.update(.05,125,self.window)
            self.assertEqual(p.ledge,'screen')
            self.assertAlmostEqual((p.angle-a-180)%360,0.)
            self.assertTrue(p.flip)

    def test_nonfullscreen_window_without_exposed_edges_remains_visible(self):
        g=self.g;g.set_mode(Mode.ROAM)
        w=Rect(-1200,-1200,3500,3500)
        for _ in range(30):p=g.update(.05,30,w)
        self.assertIsNone(g.path)
        self.assertFalse(g.attached)
        self.assertEqual(p.opacity,1.)
        self.assertEqual(p.point,g.home())

    def test_idle_desktop_roams_even_when_cursor_parked_on_pet(self):
        g=self.g;g.set_mode(Mode.ROAM)
        start=Point(500,500)
        g.pose=Pose(start,'idle')
        cursor=Point(500,445)
        poses=[g.update(.05,125,self.window,cursor,hover=True) for _ in range(1300)]
        self.assertTrue(g.free_roam)
        self.assertGreater(max(p.point.distance(start) for p in poses),100.)
        self.assertIn('screen',{p.ledge for p in poses})
        self.assertTrue(any(self.window.contains(p.point) for p in poses))

    def test_explicit_desktop_preview_does_not_require_idle_or_change_idle_threshold(self):
        g=self.g
        self.assertTrue(g.preview_desktop())
        old=g.pose.point
        for i in range(35):
            p=g.update(.05,0,self.window,Point(100+i*15,90))
        self.assertTrue(g.free_roam)
        self.assertGreater(p.point.distance(old),20.)
        for _ in range(650):p=g.update(.05,0,self.window)
        self.assertFalse(g.free_roam)
        self.assertLess(g.desktop_preview_until,g.clock)
        # Real two-minute idle still triggers normally.
        p=g.update(.05,125,self.window)
        self.assertTrue(g.free_roam)

    def test_desktop_preview_cancels_on_explicit_input_and_fullscreen(self):
        g=self.g
        for cancel in (lambda:g.keypress(),lambda:g.pet(),
                       lambda:(g.drag(Point(400,300)),g.release(True)),
                       lambda:g.set_mode(Mode.FOCUS),
                       lambda:g.update(.05,0,self.window,fullscreen=True)):
            self.assertTrue(g.preview_desktop())
            g.update(.05,0,self.window)
            cancel()
            self.assertLess(g.desktop_preview_until,g.clock)
            # Reset display state for next case.
            if g.fullscreen:
                for _ in range(8):g.update(.05,0,self.window,fullscreen=False)
            g.set_mode(Mode.AUTO)

    def test_actual_hover_during_desktop_roam_returns_home_and_holds_despite_stale_idle(self):
        g=self.g;g.set_mode(Mode.ROAM)
        g.free_roam=True;g.free_since=g.clock
        point=Point(500,450)
        g.pose=Pose(point,'walk',profile=True,free_roam=True)
        g.free_target=Point(800,600)
        g.last_cursor=Point(470,425)
        p=g.update(.033,0,self.window,Point(500,425),hover=True)
        self.assertIsNotNone(g.portal_elapsed)
        self.assertEqual(p.point,point)
        self.assertFalse(g.free_roam)
        self.assertIsNone(g.free_target)
        for _ in range(35):p=g.update(.033,125,self.window,Point(500,425),hover=False)
        self.assertEqual(p.point,g.home())
        self.assertFalse(p.free_roam)
        self.assertIsNone(g.portal_elapsed)

    def test_roam_missed_alpha_and_parked_cursor_do_not_trigger_return(self):
        g=self.g;g.set_mode(Mode.ROAM)
        g.pose=Pose(Point(500,450),'walk',profile=True,free_roam=True)
        g.free_roam=True;g.free_since=g.clock;g.free_target=Point(800,600)
        g.last_cursor=Point(480,425)
        g.update(.033,125,self.window,Point(500,425),hover=False)
        self.assertIsNone(g.portal_elapsed)
        g.update(.033,125,self.window,Point(500,425),hover=True)
        self.assertIsNone(g.portal_elapsed)

    def test_follow_mode_catchable_and_resumes_when_pointer_leaves(self):
        g=self.g;g.set_mode(Mode.FOLLOW)
        q=Point(500,400)
        g.pose=Pose(q,'walk',profile=True,heading=0.)
        # Actual native alpha hover is authoritative even if the cursor's
        # position is not near the model's old estimated silhouette.
        for _ in range(20):p=g.update(.033,0,None,Point(555,365),hover=True)
        self.assertEqual(p.point,q)
        for _ in range(60):p=g.update(.033,0,None,Point(1100,600))
        self.assertGreater(p.point.distance(q),45.)
        g.drag(Point(400,300));g.release(set_home=True)
        for _ in range(20):p=g.update(.033,0,None,Point(1100,600))
        self.assertEqual(p.point,Point(400,300))

    def test_follow_rest_hysteresis_resists_stationary_pointer_noise(self):
        g=self.g;g.set_mode(Mode.FOLLOW)
        mouse=Point(500,400)
        # Old threshold 36: successive samples straddled it, repeatedly
        # toggling walk/portrait and moving the panel at rest.
        g.pose=Pose(Point(536,482),'track')
        initial=g.pose.point
        for i in range(240):
            m=Point(mouse.x+(-1)**i*.85,mouse.y+math.sin(i*.7)*.8)
            p=g.update(1/45,0,None,m)
            self.assertEqual(p.point,initial)
            self.assertNotIn(p.state,('walk','run','hunt','angry'))
        for _ in range(100):p=g.update(1/45,0,None,Point(720,400))
        self.assertGreater(p.point.x,initial.x+100)
        for _ in range(200):p=g.update(1/45,0,None,Point(720,400))
        rest=p.point
        for i in range(160):
            p=g.update(1/45,0,None,Point(720+(-1)**i*2.,400+math.sin(i)*1.5))
            self.assertEqual(p.point,rest)
            self.assertNotIn(p.state,('walk','run','hunt','angry'))

    def test_stationary_hover_noise_never_moves_idle_pet(self):
        g=self.g;g.set_home(Point(500,500));g.pose=Pose(g.home(),'idle')
        start=g.pose.point
        for i in range(450):
            # 2.4px peak-to-peak/108pt/s raw speed at 45Hz is sensor noise,
            # not a real forehead stroke, gesture or locomotion request.
            mouse=Point(520+(-1)**i*1.2,445+math.sin(i)*.7)
            p=g.update(1/45,0,None,mouse,hover=True)
            self.assertEqual(p.point,start)
            self.assertNotIn(p.state,('hunt','angry','walk','run'))

    def _make_angry(self,g):
        g.set_home(Point(500,500));g.pose=Pose(g.home(),'idle')
        starts=0;previous=''
        for i in range(550):
            p=g.update(.033,0,None,Point(500+(-1)**i*19,450),hover=True)
            if p.state=='hunt' and previous!='hunt':starts+=1
            previous=p.state
            if p.state=='angry':break
        self.assertGreaterEqual(starts,1)
        self.assertLessEqual(starts,2)
        self.assertEqual(p.state,'angry')
        return p

    def test_persistent_shake_gets_angry_after_about_one_second(self):
        # Real pointer samples at 45 fps, with occasional late frames and
        # missed native alpha hits near the ends of the oscillation.
        for hz in (3.,7.,15.,23.):
            with self.subTest(hz=hz):
                g=Gecko(self.screen,seed=20)
                g.set_home(Point(500,500));g.pose=Pose(g.home(),'idle')
                t=0.;seen=[]
                for i in range(72):
                    dt=(1/45,1/45,.041,1/45,.017)[i%5];t+=dt
                    x=28*math.sin(t*hz*2*math.pi)
                    p=g.update(dt,0,None,Point(500+x,450),hover=abs(x)<22)
                    seen.append(p.state)
                    if p.state=='angry':break
                self.assertIn('hunt',seen)
                self.assertEqual(p.state,'angry')
                self.assertLessEqual(t,1.25)
                self.assertGreaterEqual(t,.90)

    def test_one_short_shake_hunts_but_does_not_get_angry(self):
        g=self.g;g.set_home(Point(500,500));g.pose=Pose(g.home(),'idle')
        seen=set()
        for i in range(6):
            p=g.update(1/45,0,None,Point(500+(-1)**i*20,450),hover=True)
            seen.add(p.state)
        self.assertIn('hunt',seen)
        for _ in range(110):
            p=g.update(1/45,0,None,Point(500,450),hover=True)
            seen.add(p.state)
        self.assertNotIn('angry',seen)

    def test_brisk_half_second_tease_hunts_without_anger(self):
        for hz in (3.,8.,18.):
            with self.subTest(hz=hz):
                g=Gecko(self.screen,seed=20)
                g.set_home(Point(500,500));g.pose=Pose(g.home(),'idle')
                seen=[]
                for i in range(30):
                    x=30*math.sin(i/45*hz*2*math.pi)
                    p=g.update(1/45,0,None,Point(500+x,450),hover=True)
                    seen.append(p.state)
                for i in range(80):
                    p=g.update(1/45,0,None,Point(500,450),hover=True)
                    seen.append(p.state)
                self.assertIn('hunt',seen)
                self.assertNotIn('angry',seen)

    def test_three_separate_playful_hunts_can_still_earn_anger(self):
        g=self.g;g.set_home(Point(500,500));g.pose=Pose(g.home(),'idle')
        for j in range(3):
            seen=set()
            for i in range(10):
                p=g.update(1/45,0,None,Point(500+(-1)**i*24,450),hover=True)
                seen.add(p.state)
            self.assertIn('hunt',seen)
            self.assertNotIn('angry',seen)
            for _ in range(65):
                p=g.update(1/45,0,None,Point(500,450),hover=True)
                seen.add(p.state)
            if j<2:self.assertNotIn('angry',seen)
            else:self.assertIn('angry',seen)

    def test_fast_one_way_motion_and_distant_shake_do_not_get_angry(self):
        g=self.g;g.set_home(Point(500,500));g.pose=Pose(g.home(),'idle')
        seen=set()
        for i in range(25):
            p=g.update(1/45,0,None,Point(400+i*8,450),hover=3<i<21)
            seen.add(p.state)
        self.assertNotIn('angry',seen)
        for i in range(70):
            p=g.update(1/45,0,None,Point(900+(-1)**i*30,200))
            self.assertNotIn(p.state,('angry','hunt'))

    def test_click_hover_and_drag_on_vertical_ledge_face_upright(self):
        g=self.g;g.set_mode(Mode.ROAM);g.last_window=self.window
        g.path=g._make_path(self.window)
        g.progress=g.path.nearest(Point(self.window.right+38,400))
        q,a=g.path.at(g.progress)
        self.assertGreater(abs(a),45.)
        g.pose=Pose(q,'walk',a,flip=True,profile=True,ledge='window')
        g.attached=True
        p=g.update(.033,30,self.window,Point(q.x,q.y-35),hover=True)
        self.assertEqual(p.point,q)
        self.assertEqual(p.angle,0.)
        self.assertFalse(p.flip)
        self.assertFalse(p.profile)
        self.assertEqual(p.ledge,'')
        g.pet();p=g.update(.033,30,self.window)
        self.assertEqual(p.angle,0.)
        self.assertFalse(p.flip)
        self.assertFalse(p.profile)
        self.assertEqual(p.ledge,'')
        g.drag(Point(400,300));g.release(True)
        p=g.update(.033,0,self.window)
        self.assertEqual(p.point,Point(400,300))
        self.assertEqual(p.angle,0.)
        self.assertFalse(p.profile)

    def test_feeding_manual_and_automatic_complete_in_two_seconds(self):
        g=self.g;g.feed_now()
        for _ in range(38):
            p=g.update(.05,0,None)
            self.assertEqual(p.state,'feed')
        for _ in range(5):p=g.update(.05,0,None)
        self.assertNotEqual(p.state,'feed')
        self.assertIsNone(g.feed_start)
        g.set_mode(Mode.ROAM);g.last_window=self.window
        g.path=g._make_path(self.window)
        g.progress=g.path.nearest(Point(500,162));q,a=g.path.at(g.progress)
        g.pose=Pose(q,'walk',a);g.attached=True
        g.next_feed=0.;g.next_peek=g.clock+100.
        p=g.update(.05,30,self.window)
        self.assertEqual(p.state,'feed')
        start=g.feed_start
        for _ in range(42):
            p=g.update(.05,30,self.window)
            if p.state!='feed':break
        self.assertNotEqual(p.state,'feed')
        self.assertGreaterEqual(g.clock-start,1.95)
        self.assertLessEqual(g.clock-start,2.1)

    def test_repeated_hunting_angry_then_recovers_after_cursor_leaves(self):
        g=self.g;self._make_angry(g)
        for i in range(90):
            p=g.update(.033,0,None,Point(500+(-1)**i*20,450),hover=True)
            self.assertEqual(p.state,'angry')
        for _ in range(20):p=g.update(.05,0,None,Point(1200,500))
        self.assertIsNone(g.angry_since)
        self.assertNotEqual(p.state,'angry')
        # A new visit can hunt again.
        seen=set()
        for i in range(50):
            p=g.update(.033,0,None,Point(500+(-1)**i*20,450),hover=True)
            seen.add(p.state)
        self.assertIn('hunt',seen)

    def test_angry_recovers_on_cooldown_or_deliberate_input(self):
        g=self.g;self._make_angry(g)
        for _ in range(260):p=g.update(.05,0,None,Point(500,450),hover=True)
        self.assertIsNone(g.angry_since)
        self.assertNotEqual(p.state,'angry')
        self._make_angry(g)
        g.pet();p=g.update(.05,0,None)
        self.assertIsNone(g.angry_since)
        self.assertIn(p.state,('affection','wave'))
        self._make_angry(g)
        g.keypress()
        for _ in range(12):p=g.update(.05,0,None)
        self.assertIsNone(g.angry_since)
        self.assertEqual(p.state,'keyboard')

    def test_angry_expires_hard_even_with_continuous_teasing(self):
        g=self.g;self._make_angry(g);started=g.angry_since
        for i in range(330):
            p=g.update(.033,0,None,Point(500+(-1)**i*20,450),hover=True)
            age=g.real_clock-started
            if age>=6. and age<11.:
                self.assertNotIn(p.state,('angry','hunt','affection','wave'))
        self.assertIsNone(g.angry_since)
        # After the refractory window, new shaking is allowed, but the last
        # frame's energy wasn't carried over from the refractory interval.
        seen=set()
        for i in range(75):
            p=g.update(.033,0,None,Point(500+(-1)**i*20,450),hover=True)
            seen.add(p.state)
        self.assertIn('hunt',seen)

    def test_parked_cursor_calms_for_good_without_retrigger(self):
        g=self.g;self._make_angry(g);started=g.angry_since
        for _ in range(420):
            p=g.update(.05,0,None,Point(500,450),hover=True)
            if g.real_clock-started>=6.:
                self.assertNotIn(p.state,('angry','hunt','affection','wave'))
        self.assertIsNone(g.angry_since)
        self.assertEqual(p.state,'sleep')

    def test_anger_uses_uncapped_elapsed_time_and_mode_switch_clears_pose(self):
        g=self.g;self._make_angry(g)
        p=g.update(6.2,0,None,Point(500,450),hover=True)
        self.assertNotEqual(p.state,'angry')
        self.assertIsNone(g.angry_since)
        g.set_mode(Mode.AUTO);self._make_angry(g)
        g.set_mode(Mode.PAUSE)
        p=g.update(.05,0,None)
        self.assertNotEqual(p.state,'angry')

    def test_side_stride_independent_and_stable_at_rest(self):
        g=self.g;g.set_mode(Mode.ROAM)
        g.free_roam=True;g.free_since=-42.;g.screen_edge=True
        g.path=RoundedPath(self.screen.inset(41),radius=40)
        g.progress=g.path.nearest(Point(420,41));q,a=g.path.at(g.progress)
        g.pose=Pose(q,'walk',a+180,flip=True,profile=True,ledge='screen')
        g.attached=True;g.velocity=45.;g.locomotion=.75
        g.gait=.1;g.side_gait=.2
        p=g.update(.05,125,None)
        distance=q.distance(p.point)
        self.assertAlmostEqual(p.side_gait,(.2+distance/30.)%1.)
        self.assertAlmostEqual(p.gait,(.1+distance/24.)%1.)
        g.set_mode(Mode.PAUSE);before=g.side_gait
        for _ in range(5):g.update(.05,0,None)
        self.assertEqual(before,g.side_gait)

    def test_window_roam_grooms_and_peeks_without_pointer_gesture(self):
        g=self.g;g.set_mode(Mode.ROAM)
        seen=set();last_peek=None;last_groom=None
        for _ in range(2600):
            p=g.update(.05,30,self.window,Point(500,450),hover=False)
            seen.add(p.state)
            if p.state=='groom':
                self.assertTrue(p.profile)
                self.assertEqual(p.ledge,'window')
                if last_groom is not None:self.assertEqual(p.point,last_groom)
                last_groom=p.point
            else:last_groom=None
            if p.state=='peek':
                self.assertTrue(g._valid_peek(p.point,p.angle))
                self.assertFalse(self.window.contains(p.point))
                last_peek=p.point
        self.assertIn('groom',seen)
        self.assertIn('peek',seen)
        self.assertIsNotNone(last_peek)

    def test_peek_never_tracks_cursor_around_corner_or_nonvisible_top(self):
        g=self.g;g.set_mode(Mode.ROAM);g.last_window=self.window
        g.path=g._make_path(self.window)
        g.progress=g.path.nearest(Point(self.window.right-75,162))
        q,a=g.path.at(g.progress)
        g.pose=Pose(q,'idle',a);g.attached=True;g.peek_start=g.clock
        for i in range(40):
            p=g.update(.033,0,self.window,Point(q.x+80+i*3,q.y),hover=False)
            self.assertAlmostEqual(p.point.x,q.x)
            self.assertAlmostEqual(p.point.y,q.y)
            if p.state=='peek':self.assertTrue(g._valid_peek(p.point,p.angle))
        g.set_mode(Mode.ROAM)
        # The top of this window lies outside the active display; no invented
        # substitute ledge is allowed.
        w=Rect(300,-140,600,650)
        g.next_peek=0.
        for _ in range(1200):
            p=g.update(.05,30,w)
            self.assertIsNone(g.peek_start)

    def test_natural_habitat_approach_climb_sleep_and_genuine_wake(self):
        g=self.g;g.set_mode(Mode.ROAM)
        for _ in range(120):p=g.update(.05,269,self.window)
        self.assertIsNone(g.tree_stage)
        seen=set();base=None
        for _ in range(220):
            p=g.update(.05,270,self.window,Point(20,30))
            seen.add(p.state)
            if p.tree is not None:
                if base is None:base=p.tree
                self.assertEqual(p.tree,base)
                self.assertLessEqual(p.point.distance(base),60.01)
                self.assertTrue(self.screen.contains(base))
            self.assertTrue(self.screen.contains(p.point))
            if p.state=='tree_sleep':break
        self.assertTrue({'tree_approach','tree_climb','tree_sleep'}<=seen)
        self.assertEqual(p.tree,base)
        self.assertAlmostEqual(p.point.x,base.x)
        self.assertAlmostEqual(p.point.y,base.y-40.)
        self.assertTrue(p.profile)
        self.assertLess(p.phase,.3)
        for _ in range(20):p=g.update(.05,270,self.window,Point(20,30))
        self.assertEqual(p.state,'tree_sleep')
        self.assertEqual(p.phase,1.)
        g.update(.05,0,self.window,Point(30,45))
        self.assertIsNone(g.tree_stage)
        for _ in range(12):p=g.update(.05,0,self.window,Point(30,45))
        self.assertIsNone(p.tree)
        self.assertEqual(p.point,g.home())

    def test_habitat_preview_is_bounded_and_explicit_inputs_clear_props(self):
        g=self.g;g.set_mode(Mode.FOCUS)
        self.assertTrue(g.habitat_now())
        self.assertEqual(g.mode,Mode.AUTO)
        for _ in range(220):
            p=g.update(.05,0,self.window,Point(20,30))
            if p.state=='tree_sleep':break
        self.assertEqual(p.state,'tree_sleep')
        self.assertIsNotNone(p.tree)
        for _ in range(430):p=g.update(.05,0,self.window,Point(20,30))
        self.assertIsNone(g.tree_stage)
        self.assertIsNone(p.tree)
        self.assertEqual(p.point,g.home())
        for action in (lambda:g.keypress(),lambda:g.pet(),
                       lambda:(g.drag(Point(400,300)),g.release(True)),
                       lambda:g.set_mode(Mode.FOCUS),
                       lambda:g.update(.05,0,self.window,fullscreen=True)):
            self.assertTrue(g.habitat_now())
            g.update(.05,0,self.window)
            action()
            self.assertIsNone(g.tree_stage)
            self.assertIsNone(g.pose.tree)
            if g.fullscreen:
                for _ in range(8):g.update(.05,0,self.window,fullscreen=False)
            g.set_mode(Mode.AUTO)

    def test_seeded_stress_with_window_display_mode_and_input_transitions(self):
        g=self.g;g.set_mode(Mode.ROAM)
        r=random.Random(13);window=self.window;idle=125
        for i in range(20000):
            dt=r.choice([0,.016,.033,.05,.25,.5])
            if i%137==0:
                action=r.randrange(9)
                if action==0:
                    g.drag(Point(r.randint(-200,1600),r.randint(-200,1000)))
                    g.release(set_home=True)
                elif action==1:g.set_mode(r.choice(list(Mode)))
                elif action==2:g.keypress()
                elif action==3:g.pet()
                elif action==4:g.feed_now()
                elif action==5:
                    window=r.choice([None,self.window,Rect(-100,-100,3000,2000),Rect(700,-120,950,760)])
                elif action==6:idle=r.choice([0,30,125])
                elif action==7:
                    g.set_screen(r.choice([self.screen,Rect(-1440,0,1440,900),Rect(0,0,800,600)]))
            mouse=None if i%4==0 else Point(r.randrange(1400),r.randrange(900))
            p=g.update(dt,idle,window,mouse,hover=i%13==0,fullscreen=i%2000>1900)
            for x in (p.point.x,p.point.y,p.angle,p.opacity,p.scale,p.gait,p.tail,p.locomotion):
                self.assertTrue(math.isfinite(x),(i,p))
            self.assertTrue(g.screen.contains(p.point),(i,g.screen,p))
            self.assertGreaterEqual(p.opacity,0)
            self.assertLessEqual(p.opacity,1)
            if g.attached:self.assertIsNotNone(g.path,(i,p))


if __name__=='__main__':
    unittest.main()
