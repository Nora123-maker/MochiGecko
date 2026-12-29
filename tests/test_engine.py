import unittest
from mochi.engine import Gecko, Point, Rect, Mode, RoundedPath, Pose, EdgeSpan, visible_exterior, crosses_window, covers_display, select_main_window, approach_route, docking_plan
from mochi.sprites import files, sprite, index_for, SKINS, compose_pose, animation_key, window_occlusion, alpha_hits_window, fit_outside_window
from mochi.rig import eye_patch,deform,tail_layer,head_layer,paw_layer
from PIL import ImageChops
from mochi.puppet import knee,foot_track,draw_puppet
from mochi.crawler import draw_crawler,crawl_foot,centerline,dorsal_head

class Geometry(unittest.TestCase):
    def test_perimeter_corners(self):
        r=Rect(10,20,300,200)
        self.assertEqual(r.on_perimeter(0),(Point(10,20),0))
        self.assertEqual(r.on_perimeter(300),(Point(310,20),-90))
        self.assertEqual(r.on_perimeter(500),(Point(310,220),180))
        self.assertEqual(r.on_perimeter(800),(Point(10,220),90))
        self.assertEqual(r.on_perimeter(1000),(Point(10,20),0))
    def test_nearest_on_edges(self):
        r=Rect(100,100,300,200)
        for p in [Point(40,155),Point(450,120),Point(300,350),Point(225,50)]:
            q,s=r.nearest_perimeter(p)
            self.assertEqual(q,r.on_perimeter(s)[0])
    def test_negative_coordinates(self):
        r=Rect(-200,-100,250,300)
        self.assertEqual(r.intersection(Rect(-220,-80,200,180)),Rect(-200,-80,180,180))

    def test_full_display_geometry(self):
        display=Rect(0,0,1440,900)
        self.assertTrue(covers_display(Rect(0,0,1440,900),[display]))
        self.assertFalse(covers_display(Rect(0,25,1440,815),[display]))
        self.assertFalse(covers_display(Rect(50,0,1390,900),[display]))
    def test_docking_plans_stop_outside_whole_body_envelope(self):
        screen=Rect(0,0,1440,900);w=Rect(300,180,600,380)
        origin=Point(1250,850);path=visible_exterior(w,screen,origin)
        plan=docking_plan(origin,path,w,screen)
        self.assertIsNotNone(plan)
        progress,q,angle,stage,route,obstacle,direction,curve=plan
        self.assertGreater(stage.distance(q),25)
        self.assertFalse(obstacle.contains(stage))
        for a,b in zip([origin]+list(route),route):self.assertFalse(crosses_window(a,b,obstacle))
        self.assertEqual(curve.at(0),stage);self.assertEqual(curve.at(curve.length),q)
        for a in curve.samples:self.assertFalse(w.contains(a))
    def test_approach_routes_around_window(self):
        w=Rect(200,200,400,300);screen=Rect(0,0,1000,800)
        origin=Point(100,350);target=Point(700,350)
        route=approach_route(origin,target,w,screen)
        self.assertIsNotNone(route);self.assertGreater(len(route),1)
        for a,b in zip([origin]+route,route):self.assertFalse(crosses_window(a,b,w))
        self.assertIsNone(approach_route(Point(350,350),target,w,screen))
    def test_window_picker_ignores_transient_popup(self):
        d=Rect(0,0,1440,900)
        popup=Rect(800,100,190,160);main=Rect(10,80,1000,720)
        self.assertEqual(select_main_window([popup,main],[d]),main)
        self.assertEqual(select_main_window([main,popup],[d]),main)
    def test_outside_path_has_no_inside_corner(self):
        w=Rect(200,200,500,300)
        path=visible_exterior(w,Rect(0,0,1440,900),Point(0,0))
        self.assertTrue(path.closed)
        for i in range(1000):self.assertFalse(w.contains(path.at(i*path.length/1000)[0]))
    def test_cross_window(self):
        w=Rect(100,100,100,100)
        self.assertTrue(crosses_window(Point(0,150),Point(300,150),w))
        self.assertFalse(crosses_window(Point(0,90),Point(300,90),w))

class Behavior(unittest.TestCase):
    def setUp(self):
        self.g=Gecko(Rect(0,0,1440,900),delay=20,speed=80,seed=8)
        self.w=Rect(300,200,600,400)
    def advance(self,n,idle=30,window=None):
        for _ in range(n):self.g.update(.1,idle,window or self.w)
    def test_auto_waits_then_traverses_all_four_edges(self):
        self.advance(10,idle=2)
        self.assertEqual(self.g.pose.state,'idle')
        angles=set()
        for _ in range(1200):angles.add(round(self.g.update(.1,30,self.w).angle/90)*90%360)
        self.assertEqual(angles,{0,90,180,270})
        self.assertTrue(self.g.attached)
    def test_new_window_retargets_without_teleport(self):
        self.advance(150)
        prev=self.g.pose.point
        next_pose=self.g.update(.1,30,Rect(50,80,700,650))
        self.assertLessEqual(prev.distance(next_pose.point),8.00001)
    def test_activity_returns_to_home(self):
        self.advance(200)
        self.g.keypress();self.advance(20,idle=0)
        self.assertEqual(self.g.pose.point,self.g.home())
        self.assertEqual(self.g.pose.state,'idle')
    def test_modes(self):
        self.g.set_mode(Mode.ROAM); self.advance(200,idle=0); self.assertTrue(self.g.attached)
        self.g.set_mode(Mode.PAUSE); p=self.g.pose; self.advance(50);self.assertEqual(p,self.g.pose)
        self.g.set_mode(Mode.FOCUS);self.advance(300);self.assertEqual(self.g.pose.point,self.g.home())
    def test_drag_then_rest_until_idle(self):
        self.g.drag(Point(100,200));self.g.release();self.advance(5,idle=1)
        self.assertEqual(self.g.pose.point,Point(100,200))
        self.advance(300); self.assertTrue(self.g.attached)
    def test_portal_short_and_disappears_before_reappearing(self):
        self.advance(150)
        distant=self.g.pose.point
        self.g.keypress()
        p1=self.g.update(.08,0,self.w)
        self.assertEqual(p1.point,distant)
        self.assertLess(p1.opacity,1.)
        p2=self.g.update(.10,0,self.w)
        self.assertEqual(p2.point,self.g.home())
        self.assertLess(p2.opacity,.05)
        self.g.update(.18,0,self.w)
        self.assertEqual(self.g.pose.point,self.g.home())
        self.assertEqual(self.g.pose.state,'keyboard')
    def test_typing_paw_alternates(self):
        self.g.keypress();p=self.g.update(.01,0,self.w)
        self.g.keypress();q=self.g.update(.01,0,self.w)
        self.assertEqual(p.state,'keyboard');self.assertEqual(q.state,'keyboard')
        self.assertNotEqual(p.tap,q.tap)
    def test_click_and_custom_home(self):
        self.g.drag(Point(420,500));self.g.release(set_home=True)
        self.assertEqual(self.g.home(),Point(420,500))
        self.g.pet();p=self.g.update(.12,0,self.w)
        self.assertGreater(p.lift,0)
    def test_mouse_follow_keeps_distance(self):
        self.g.set_mode(Mode.FOLLOW)
        mouse=Point(600,400)
        for _ in range(250):p=self.g.update(.1,0,self.w,mouse)
        self.assertLess(p.point.distance(mouse),120);self.assertGreater(p.point.distance(mouse),20)
    def test_random_walk_pauses(self):
        self.g.set_mode(Mode.ROAM)
        seen=set()
        for _ in range(500):seen.add(self.g.update(.1,30,self.w).state)
        self.assertIn('idle',seen);self.assertIn('walk',seen)
    def test_rounded_corner_continuous(self):
        path=RoundedPath(self.w)
        a,ang=path.at(0)
        for i in range(1,1001):
            b,bang=path.at(i*path.length/1000)
            self.assertLess(a.distance(b),path.length/1000+.001)
            self.assertLess(abs((bang-ang+180)%360-180),15)
            a,ang=b,bang
    def test_mouse_activity_triggers_portal(self):
        self.advance(150)
        self.g.update(.05,30,self.w,Point(15,15))
        self.g.update(.05,0,self.w,Point(50,15))
        self.assertIsNotNone(self.g.portal_elapsed)
        for _ in range(10):p=self.g.update(.05,0,self.w,Point(50,15))
        self.assertEqual(p.point,self.g.home())
    def test_hover_nuzzle_and_lick(self):
        self.g.drag(Point(420,500));self.g.release(set_home=True)
        cursor=Point(430,450)
        seen=[]
        for _ in range(45):
            p=self.g.update(.05,0,self.w,cursor,hover=True)
            if p.state=='affection':seen.append(p.phase)
        self.assertTrue(seen);self.assertGreater(max(seen),.8)
        self.assertIsNone(self.g.portal_elapsed)
    def test_fast_hover_shake_preempts_lick(self):
        self.g.drag(Point(420,500));self.g.release(set_home=True)
        for _ in range(6):p=self.g.update(.033,0,self.w,Point(420,450),hover=True)
        self.assertEqual(p.state,'affection')
        for i in range(6):
            p=self.g.update(.033,0,self.w,Point(420+(-1)**i*19,450),hover=True)
            if p.state=='hunt':break
        self.assertEqual(p.state,'hunt')
        for _ in range(35):p=self.g.update(.033,0,self.w,Point(440,450),hover=False)
        self.assertNotEqual(p.state,'hunt')
        self.assertIsNone(self.g.portal_elapsed)
    def test_real_alpha_hover_and_shake_then_recover(self):
        self.g.set_home(Point(500,600))
        self.g.pose=Pose(self.g.home(),'idle')
        seen=set()
        for i in range(90):
            mouse=Point(500+(-1)**i*13,540) if 7<i<35 else Point(503,540)
            im=compose_pose('leopard',self.g.pose,i/30)
            x=int((mouse.x-self.g.pose.point.x)/224*384+192)
            y=int((mouse.y-self.g.pose.point.y)/224*384+192)
            hover=0<=x<384 and 0<=y<384 and im.getpixel((x,y))[3]>=40
            p=self.g.update(1/30,0,self.w,mouse,hover)
            if i<35:seen.add(p.state)
            elif i>50:self.assertNotEqual(p.state,'hunt')
        self.assertIn('affection',seen);self.assertIn('hunt',seen)
    def test_pointer_motion_really_moves_pet_in_both_directions(self):
        self.g.set_home(Point(420,500));self.g.pose=Pose(self.g.home(),'idle')
        start=self.g.pose.point
        for i in range(35):
            p=self.g.update(.033,0,self.w,Point(420+i*1.4,445),hover=True)
        self.assertGreater(p.point.x,start.x+9)
        right=p.point.x
        for i in range(60):
            p=self.g.update(.033,0,self.w,Point(469-i*1.4,445),hover=True)
        self.assertLess(p.point.x,right-12)
        self.assertLess(p.look_x,0)
        self.assertIn(p.state,('track','stroke','affection','idle'))
    def test_actual_hover_during_window_exploration_returns_home(self):
        w=self.w;self.g.set_mode(Mode.ROAM);self.g.last_window=w
        self.g.path=self.g._make_path(w);self.g.progress=self.g.path.nearest(Point(520,196))
        q,a=self.g.path.at(self.g.progress);self.g.pose=Pose(q,'idle',a);self.g.attached=True
        self.g.last_cursor=Point(q.x-30,q.y-20)
        p=self.g.update(.033,0,w,Point(q.x,q.y-20),hover=True)
        self.assertIsNotNone(self.g.portal_elapsed)
        self.assertEqual(p.point,q)
        self.assertLess(p.opacity,1.)
        for _ in range(18):p=self.g.update(.033,0,w,Point(q.x,q.y-20),hover=False)
        self.assertEqual(p.point,self.g.home())
        self.assertFalse(self.g.attached)
    def test_no_reported_window_does_not_create_fake_edge(self):
        self.g.set_mode(Mode.ROAM)
        for _ in range(60):self.g.update(.05,30,None)
        self.assertIsNone(self.g.path);self.assertFalse(self.g.attached)
    def test_peek_reacts_to_mouse_position_and_direction(self):
        w=self.w;self.g.set_mode(Mode.ROAM);self.g.last_window=w
        self.g.path=self.g._make_path(w);self.g.progress=self.g.path.nearest(Point(500,196))
        q,a=self.g.path.at(self.g.progress);self.g.pose=Pose(q,'idle',a);self.g.attached=True
        self.g.peek_start=self.g.clock
        for i in range(18):p=self.g.update(.033,30,w,Point(q.x+20,q.y-33),hover=True)
        before=p.point.x
        for i in range(24):p=self.g.update(.033,30,w,Point(q.x-24,q.y-28),hover=True)
        self.assertEqual(p.state,'peek')
        self.assertAlmostEqual(p.point.x,before)
        self.assertLess(p.look_x,0)
        self.assertLess(p.lift,-55)
    def test_gentle_forehead_stroke_is_live_not_clip(self):
        self.g.set_home(Point(420,500));self.g.pose=Pose(self.g.home(),'idle')
        seen=set()
        for i in range(45):
            p=self.g.update(.033,0,self.w,Point(405+i*.9,445),hover=True)
            seen.add(p.state)
        self.assertIn('stroke',seen)
        self.assertNotIn('hunt',seen)
        self.assertNotIn('affection',seen)
    def test_stationary_mouse_never_loops_greeting(self):
        self.g.set_home(Point(420,500));self.g.pose=Pose(self.g.home(),'idle')
        mouse=Point(435,445);seen=[];p0=self.g.pose.point
        for _ in range(600):
            p=self.g.update(.033,0,self.w,mouse,hover=True)
            if not seen or seen[-1]!=p.state:seen.append(p.state)
            self.assertEqual(p.point,p0)
        self.assertEqual(seen.count('affection'),1)
        self.assertEqual(seen.count('wave'),0)
        self.assertIn('settle',seen);self.assertEqual(seen[-1],'sleep')
    def test_second_visit_different_greeting_and_wake(self):
        self.g.set_home(Point(420,500));self.g.pose=Pose(self.g.home(),'idle')
        mouse=Point(435,445)
        for _ in range(260):p=self.g.update(.033,0,self.w,mouse,hover=True)
        self.assertEqual(p.state,'sleep')
        for _ in range(30):p=self.g.update(.033,0,self.w,Point(20,20),hover=False)
        states=set()
        for _ in range(90):states.add(self.g.update(.033,0,self.w,mouse,hover=True).state)
        self.assertIn('wave',states);self.assertNotIn('affection',states)
    def test_continuous_climbing_join_no_in_place_turn_or_clipped_body(self):
        cases=[(Rect(300,180,600,380),Point(1250,850)),(Rect(880,140,680,580),Point(500,830)),(Rect(-120,90,760,640),Point(1250,840))]
        for w,o in cases:
            self.g=Gecko(Rect(0,0,1440,900),speed=80,seed=2);self.g.set_home(o);self.g.set_mode(Mode.ROAM);self.g.pose=Pose(o,'idle')
            seen=[];last=o;previous_heading=None;max_bend=0
            for i in range(520):
                p=self.g.update(.033,30,w)
                if not seen or seen[-1]!=p.state:seen.append(p.state)
                if p.state=='climb':
                    self.assertGreater(last.distance(p.point),.001)
                    self.assertFalse(w.contains(p.point))
                if p.heading is not None and previous_heading is not None and p.profile:
                    self.assertLess(abs((p.heading-previous_heading+180)%360-180),50)
                previous_heading=p.heading;last=p.point
                max_bend=max(max_bend,abs(p.front_bend),abs(p.rear_bend))
                if i%5==0:
                    for skin in SKINS:
                        im=compose_pose(skin,p,i*.033)
                        q=fit_outside_window(im,p,w,self.g.screen,edge=self.g.attached or p.state=='climb')
                        self.assertIsNotNone(q);self.assertLess(q.distance(p.point),10)
                        self.assertFalse(alpha_hits_window(im,q,w))
                if self.g.attached:break
            self.assertTrue(self.g.attached)
            self.assertEqual(p.point,self.g.dock_target)
            self.assertIn('run',seen);self.assertIn('climb',seen)
            self.assertNotIn('align',seen);self.assertNotIn('dock',seen)
            self.assertGreater(max_bend,3)
    def test_safe_approach_actually_runs_and_walks(self):
        self.g.set_mode(Mode.ROAM)
        self.g.pose=Pose(Point(1200,795),'idle')
        seen=set();previous=self.g.pose.point
        for _ in range(400):
            p=self.g.update(.033,30,self.w)
            seen.add(p.state)
            self.assertFalse(self.w.contains(p.point))
            self.assertLess(previous.distance(p.point),self.g.run_speed*.033+.1)
            previous=p.point
            if self.g.attached:break
        self.assertTrue(self.g.attached)
        self.assertIn('run',seen);self.assertIn('walk',seen)
    def test_social_art_states_render(self):
        for skin in SKINS:
            self.assertEqual(len(files(skin,'run')),4);self.assertEqual(len(files(skin,'social')),4)
            for state in ('run','sniff','wave','settle','sleep'):
                for step in range(12):
                    p=Pose(Point(0,0),state,phase=step/12,gait=step/12)
                    im=compose_pose(skin,p,step/20)
                    self.assertEqual(im.size,(384,384))
                    self.assertGreater(im.getchannel('A').getextrema()[1],200)
    def test_fast_distant_mouse_does_not_hunt(self):
        for i in range(50):
            p=self.g.update(.033,0,self.w,Point(200+(-1)**i*40,200),hover=False)
            self.assertNotEqual(p.state,'hunt')
    def test_hover_latency_and_continuous_look(self):
        self.g.drag(Point(420,500));self.g.release(set_home=True)
        for i in range(4):p=self.g.update(.033,0,self.w,Point(455,450),hover=True)
        self.assertIn(p.state,('sniff','track','affection'))
        self.assertGreater(p.look_x,.1)
        self.assertEqual(p.scale,1)
    def test_gait_stops_on_rest(self):
        self.advance(150)
        self.assertGreater(self.g.gait,0)
        self.g.set_mode(Mode.PAUSE)
        prev=self.g.gait;self.advance(30)
        self.assertEqual(prev,self.g.gait)
    def test_feeding_then_resumes(self):
        self.g.set_mode(Mode.ROAM)
        seen_feed=False;finished=False
        for _ in range(1800):
            p=self.g.update(.1,30,self.w)
            if p.state=='feed':seen_feed=True
            if seen_feed and p.state=='walk':finished=True;break
        self.assertTrue(seen_feed);self.assertTrue(finished)
    def test_feed_interrupt_typing(self):
        self.g.set_mode(Mode.ROAM)
        for _ in range(1800):
            p=self.g.update(.1,30,self.w)
            if p.state=='feed':break
        self.assertEqual(p.state,'feed')
        self.g.keypress();self.assertIsNone(self.g.feed_start)
        for _ in range(9):p=self.g.update(.05,0,self.w)
        self.assertEqual(p.state,'keyboard')
    def test_partial_window_clips_to_real_edges_only(self):
        # Window goes beyond the right/top display edges. The pet must stick to
        # actual outside edges rather than the inset/cropped bounding box.
        w=Rect(650,-120,950,760)
        self.advance(180,window=w)
        self.assertIsInstance(self.g.path,EdgeSpan)
        seen=[]
        for _ in range(700):
            pose=self.g.update(.05,30,w)
            if self.g.attached:
                seen.append(pose)
                self.assertFalse(w.contains(pose.point))
                self.assertTrue(self.g.screen.contains(pose.point))
        self.assertTrue(seen)
    def test_no_fake_edge_if_window_covers_entire_screen(self):
        w=Rect(-1230,-1230,3600,3600)
        self.assertIsNone(self.g._make_path(w))
        self.advance(40,window=w)
        self.assertFalse(self.g.attached)
        self.assertEqual(self.g.pose.point,self.g.home())
    def test_open_span_reverses_without_wrap(self):
        w=Rect(650,-120,950,760)
        path=self.g._make_path(w)
        self.assertIsInstance(path,EdgeSpan)
        self.g.path=path;self.g.progress=path.length-1;self.g.direction=1
        self.g._advance_path(10)
        self.assertEqual(self.g.progress,path.length)
        self.assertEqual(self.g.direction,1)
        self.assertIsNotNone(self.g.turn_curve)
        points=[]
        for _ in range(180):
            if self.g.turn_curve is None:break
            p=self.g._turn_step(.033);points.append(p.point)
            self.assertFalse(w.contains(p.point))
        self.assertGreater(len(set(points)),8)
        self.assertEqual(self.g.direction,-1)
        self.assertIsNone(self.g.turn_curve)
    def test_fullscreen_portal_hides_and_reappears_even_when_paused(self):
        self.g.set_mode(Mode.PAUSE)
        self.g.update(.05,30,self.w,fullscreen=True)
        self.assertGreater(self.g.pose.opacity,0)
        for _ in range(8):p=self.g.update(.05,30,self.w,fullscreen=True)
        self.assertEqual(p.opacity,0)
        self.g.keypress();self.assertLess(self.g.keyboard_until,0)
        for _ in range(10):p=self.g.update(.05,0,self.w,fullscreen=False)
        self.assertEqual(p.opacity,1)
        self.assertEqual(p.point,self.g.home())
    def test_peek_then_rejoin_path(self):
        w=self.w;self.g.set_mode(Mode.ROAM);self.g.last_window=w
        self.g.path=self.g._make_path(w)
        self.g.progress=self.g.path.nearest(Point(w.x+w.w/2,w.y-4))
        q,ang=self.g.path.at(self.g.progress);self.g.pose=Pose(q,'idle',ang)
        self.g.attached=True;self.g.next_peek=0
        self.g.update(.05,30,w)
        self.assertIsNotNone(self.g.peek_start)
        for _ in range(15):p=self.g.update(.05,30,w)
        self.assertLess(p.lift,-90)
        self.assertFalse(w.contains(p.point))
        for _ in range(80):p=self.g.update(.05,30,w)
        self.assertNotEqual(p.state,'peek')
    def test_move_window_across_pet_portals_not_walks_through(self):
        self.g.set_mode(Mode.ROAM)
        w=Rect(200,150,1000,600);self.g.pose=Pose(Point(700,400),'walk')
        first=self.g.update(.05,30,w)
        self.assertIsNotNone(self.g.portal_target)
        self.assertLess(first.opacity,1)
        for _ in range(12):p=self.g.update(.05,30,w)
        self.assertTrue(self.g.attached);self.assertFalse(w.contains(p.point))

class LedgeAndDesktop(unittest.TestCase):
    def setUp(self):
        self.screen=Rect(0,0,1440,900);self.window=Rect(300,200,600,400)
        self.g=Gecko(self.screen,delay=10,seed=20)
    def test_two_idle_stages_and_physical_screen_edge(self):
        for _ in range(250):p=self.g.update(.05,10,self.window)
        self.assertTrue(self.g.attached);self.assertEqual(p.ledge,'window')
        points=[];views=set()
        for _ in range(1300):
            p=self.g.update(.05,125,self.window)
            points.append(p.point);views.add(p.ledge)
            self.assertTrue(self.screen.contains(p.point))
        self.assertTrue(self.g.free_roam)
        self.assertTrue(any(self.window.contains(x) for x in points))
        self.assertIn('screen',views)
        self.assertIn('',views)
        self.g.keypress()
        for _ in range(20):p=self.g.update(.05,0,self.window)
        self.assertFalse(self.g.free_roam);self.assertEqual(p.point,self.g.home())
    def test_manual_feeding_visible_despite_menu_mouse_movement(self):
        self.g.feed_now()
        seen=[]
        for i in range(35):
            p=self.g.update(.05,0,self.window,Point(20+i*15,15))
            seen.append(p.state)
        self.assertTrue(all(s=='feed' for s in seen))
        self.g.keypress()
        self.assertFalse(self.g.manual_feed)
    def test_ledge_view_and_only_small_toe_overlap(self):
        for skin in SKINS:
            for a,p0 in ((0,Point(550,162)),(-90,Point(938,400)),(180,Point(550,638)),(90,Point(262,400))):
                p=Pose(p0,'walk',angle=a,ledge='window',locomotion=1.,gait=.42,profile=True)
                self.assertEqual(animation_key(skin,p,1)[0],'ledge')
                im=compose_pose(skin,p,1)
                q=fit_outside_window(im,p,self.window.inset(4),self.screen,edge=True)
                self.assertIsNotNone(q)
                self.assertFalse(alpha_hits_window(im,q,self.window.inset(4)))
                self.assertLess(q.distance(p.point),8)
            p=Pose(Point(400,100),'walk',locomotion=1.,profile=True)
            self.assertEqual(animation_key(skin,p,1)[0],'crawler')
    def test_independent_tail_tip_front_and_dorsal(self):
        for skin in SKINS:
            a=compose_pose(skin,Pose(Point(0,0),'idle',tail_tip=-.9),1)
            b=compose_pose(skin,Pose(Point(0,0),'idle',tail_tip=.9),1)
            self.assertNotEqual(a.tobytes(),b.tobytes())
            self.assertEqual(a.crop((110,40,210,120)).tobytes(),b.crop((110,40,210,120)).tobytes())
            a=draw_crawler(skin,.25,.8,.25,0,0,0,0,-1)
            b=draw_crawler(skin,.25,.8,.25,0,0,0,0,1)
            self.assertEqual(a.crop((100,50,284,220)).tobytes(),b.crop((100,50,284,220)).tobytes())
            self.assertNotEqual(a.tobytes(),b.tobytes())

class Art(unittest.TestCase):
    def test_five_complete_skin_packs(self):
        self.assertEqual(set(SKINS),{'leopard','crested','fat_tail','gargoyle','giant'})
        from mochi.skins import complete,ASSETS
        for skin in SKINS:
            self.assertTrue(complete(skin))
            self.assertEqual(len(list((ASSETS/skin).rglob('*.png'))),85 if skin in ('leopard','fat_tail') else 84)
    def test_all_species_and_frames(self):
        for skin in SKINS:
            self.assertEqual(len(files(skin,'idle')),6)
            self.assertEqual(len(files(skin,'walk')),8)
            self.assertEqual(len(files(skin,'typing')),4)
            self.assertGreaterEqual(len(files(skin,'keyboard')),6)
            self.assertEqual(len(files(skin,'affection')),6)
            self.assertEqual(len(files(skin,'feed')),12)
            for state in ['idle','walk','typing','keyboard','affection','feed']:
                for n in range(len(files(skin,state))):
                    for angle in [0,-90,90,180]:
                        im=sprite(skin,state,n,angle)
                        self.assertEqual(im.size,(384,384))
                        self.assertEqual(im.getpixel((0,0))[3],0)
                        self.assertGreater(im.getchannel('A').getextrema()[1],200)
    def test_keyboard_rest_and_blink(self):
        for skin in SKINS:
            self.assertEqual(index_for(skin,'keyboard',2,0,.5),0)
            self.assertEqual(index_for(skin,'keyboard',2,0,.01),1)
            self.assertEqual(index_for(skin,'keyboard',2,1,.01),3)
            self.assertIn(index_for(skin,'keyboard',4.5,0,.01),[2,5])
            self.assertEqual(index_for(skin,'affection',2,0,.59),3)
    def test_blink_changes_only_eye_regions(self):
        for skin in SKINS:
            base=sprite(skin,'idle',0)
            closed=sprite(skin,'idle',3)
            im=eye_patch(base,closed,skin,'idle',1)
            self.assertEqual(base.crop((0,125,384,384)).tobytes(),im.crop((0,125,384,384)).tobytes())
            self.assertNotEqual(base.tobytes(),im.tobytes())
    def test_rigid_tail_joint_preserves_entire_eyes_and_muzzle(self):
        for skin in SKINS:
            base=sprite(skin,'idle',0)
            left=tail_layer(base,skin,'idle',-1)
            right=tail_layer(base,skin,'idle',1)
            region=(115,45,220,120)
            self.assertEqual(base.crop(region).tobytes(),left.crop(region).tobytes())
            self.assertEqual(base.crop(region).tobytes(),right.crop(region).tobytes())
            self.assertNotEqual(left.crop((242,80,302,176)).tobytes(),right.crop((242,80,302,176)).tobytes())
    def test_live_track_pose_actually_changes_local_image(self):
        for skin in SKINS:
            a=compose_pose(skin,Pose(Point(0,0),'track',look_x=-.8,look_y=-.6,reach=.9,tail=-.7),1)
            b=compose_pose(skin,Pose(Point(0,0),'track',look_x=.8,look_y=.6,reach=.9,tail=.7),1)
            self.assertNotEqual(a.tobytes(),b.tobytes())
            self.assertNotEqual(a.crop((108,40,228,120)).tobytes(),b.crop((108,40,228,120)).tobytes())
    def test_tail_independent(self):
        for skin in SKINS:
            base=sprite(skin,'idle',0)
            a=deform(base,skin,'idle',1,0,0)
            b=deform(base,skin,'idle',-1,0,0)
            self.assertNotEqual(a.crop((235,70,305,180)).tobytes(),b.crop((235,70,305,180)).tobytes())
            self.assertEqual(a.crop((110,40,210,120)).tobytes(),b.crop((110,40,210,120)).tobytes())
    def test_rig_all_states(self):
        for skin in SKINS:
            for st in ('idle','keyboard','walk','affection','hunt','feed'):
                for i in range(12):
                    pose=Pose(Point(0,0),st,phase=i/12,look_x=.65,look_y=-.4,gait=i/12)
                    im=compose_pose(skin,pose,i/10)
                    self.assertEqual(im.size,(384,384))
                    self.assertEqual(im.getpixel((0,0))[3],0)
    def test_authored_action_assets_and_distinct_sequences(self):
        for skin in SKINS:
            self.assertEqual(len(files(skin,'lick')),4)
            self.assertEqual(len(files(skin,'hunt')),4)
            lick=compose_pose(skin,Pose(Point(0,0),'affection',phase=.16),1)
            hunt=compose_pose(skin,Pose(Point(0,0),'hunt',phase=.36),1)
            self.assertNotEqual(lick.tobytes(),hunt.tobytes())
    def test_peek_masks_body_behind_actual_window(self):
        for skin in SKINS:
            p=Pose(Point(350,196),'peek',lift=-100,phase=.5)
            before=compose_pose(skin,p,1.)
            window=Rect(100,200,500,300)
            after=window_occlusion(before,p,window)
            # The top of the window is ~199px in sprite coordinates.
            self.assertIsNone(after.getchannel('A').crop((0,199,384,384)).getbbox())
            self.assertIsNotNone(after.getchannel('A').getbbox())
            self.assertNotEqual(before.tobytes(),after.tobytes())
    def test_two_bone_lengths_and_ground_stance(self):
        from math import hypot
        hip=(0.,0.);K,F=knee(hip,(10.,35.),21.,21.,1)
        self.assertAlmostEqual(hypot(K[0],K[1]),21,places=5)
        self.assertAlmostEqual(hypot(F[0]-K[0],F[1]-K[1]),21,places=5)
        a=foot_track(.1,1,0,150,183);b=foot_track(.2,1,0,150,183)
        self.assertEqual(a[1],b[1])
        self.assertAlmostEqual((a[0]-b[0]),24*(384/224)*.1,places=5)
    def test_puppet_is_continuous_and_never_uses_old_walk_frames(self):
        for skin in SKINS:
            a=Pose(Point(0,0),'walk',gait=.101,locomotion=1.,profile=True)
            b=Pose(Point(0,0),'walk',gait=.135,locomotion=1.,profile=True)
            self.assertEqual(animation_key(skin,a,1.)[0],'crawler')
            self.assertNotEqual(compose_pose(skin,a,1.).tobytes(),compose_pose(skin,b,1.).tobytes())
            for phase in range(0,72,3):
                rig=draw_puppet(skin,phase/72,1.8,.5,0,0)
                self.assertLessEqual(rig.getchannel('A').getbbox()[3],192)
    def test_dorsal_blink_keeps_skull_and_snout_fixed(self):
        for skin in SKINS:
            a=dorsal_head(skin,0);b=dorsal_head(skin,1)
            w,h=a.size
            self.assertEqual(a.size,b.size)
            center=(round(w*.36),0,round(w*.64),h)
            self.assertEqual(a.crop(center).tobytes(),b.crop(center).tobytes())
            self.assertNotEqual(a.tobytes(),b.tobytes())
    def test_flexible_crawler_spine_and_diagonal_feet(self):
        for skin in SKINS:
            straight=draw_crawler(skin,.25,1.,.5,0,0,0,0)
            bending=draw_crawler(skin,.25,1.,.5,0,32,-30,0)
            self.assertNotEqual(straight.tobytes(),bending.tobytes())
            self.assertIsNotNone(bending.getchannel('A').getbbox())
        foot_a,peel_a=crawl_foot(.10,1,0,(150,160),-1)
        foot_b,peel_b=crawl_foot(.20,1,0,(150,160),-1)
        swing,peel=crawl_foot(.85,1,0,(150,160),-1)
        self.assertEqual(peel_a,0);self.assertEqual(peel_b,0)
        self.assertAlmostEqual(foot_b[1]-foot_a[1],24*(384/224)*.1)
        self.assertGreater(peel,0)
    def test_collision_guard_moves_intact_body_instead_of_clipping(self):
        screen=Rect(0,0,1440,900);win=Rect(300,200,600,380)
        pose=Pose(Point(880,420),'walk',angle=-90,locomotion=1.,profile=True)
        im=compose_pose('leopard',pose,1)
        original=im.tobytes()
        self.assertTrue(alpha_hits_window(im,pose.point,win))
        q=fit_outside_window(im,pose,win,screen,edge=True)
        self.assertIsNotNone(q)
        self.assertFalse(alpha_hits_window(im,q,win))
        self.assertEqual(im.tobytes(),original)
    def test_blink_timing(self):
        self.assertEqual(index_for('leopard','idle',2),0)
        self.assertNotEqual(index_for('leopard','idle',4.8),0)

if __name__=='__main__':unittest.main()
