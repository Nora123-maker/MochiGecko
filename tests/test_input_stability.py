from __future__ import annotations
import unittest
from PIL import Image,ImageDraw
from mochi.engine import Point,Rect
from mochi.input import (SpriteHitRegion,PointerCapture,pointer_gate,
                         retain_drag_display,keep_sprite_visible,wants_window_occlusion,
                         IdleActivity,RecentClick)


class InputStabilityTests(unittest.TestCase):
    def setUp(self):
        self.im=Image.new('RGBA',(384,384))
        ImageDraw.Draw(self.im).rectangle((218,152,278,210),fill=(60,140,110,255))
        self.region=SpriteHitRegion(self.im,224.)
        self.displayed=Point(500,280)
        self.logical=Point(455,280)

    def screenpoint(self,x,y):
        return Point(self.displayed.x+(x-192)*224/384,
                     self.displayed.y+(y-192)*224/384)

    def test_region_tracks_displayed_not_logical_anchor(self):
        p=self.screenpoint(250,180)
        self.assertTrue(self.region.contains(p,self.displayed))
        self.assertFalse(self.region.contains(p,self.logical))
        self.assertFalse(self.region.contains(self.displayed,self.displayed))

    def test_bounded_padding_catches_thin_animated_edges(self):
        edge=self.screenpoint(215,180)
        self.assertFalse(self.region.contains(edge,self.displayed))
        self.assertTrue(self.region.contains(edge,self.displayed,padding=3.))
        self.assertFalse(self.region.contains(self.screenpoint(205,180),self.displayed,padding=3.))

    def test_padding_never_leaks_beyond_panel_or_blank_sprite(self):
        im=Image.new('RGBA',(384,384))
        im.putpixel((0,190),(255,0,0,255))
        region=SpriteHitRegion(im,224.)
        self.assertFalse(region.contains(self.screenpoint(-.001,190),self.displayed,padding=4.))
        self.assertFalse(SpriteHitRegion(Image.new('RGBA',(384,384)),224.).contains(
            self.displayed,self.displayed,padding=4.))

    def test_window_occlusion_alpha_is_not_clickable(self):
        cropped=self.im.copy()
        ImageDraw.Draw(cropped).rectangle((240,150,280,215),fill=(0,0,0,0))
        region=SpriteHitRegion(cropped,224.)
        self.assertFalse(region.contains(self.screenpoint(260,180),self.displayed,padding=4))
        self.assertTrue(region.contains(self.screenpoint(225,180),self.displayed))

    def test_drag_uses_displayed_center_and_native_threshold(self):
        cap=PointerCapture()
        p=self.screenpoint(250,180)
        self.assertTrue(cap.begin(p,self.displayed,12.))
        self.assertFalse(cap.begin(p,self.logical,12.01))
        self.assertIsNone(cap.move(Point(p.x+3,p.y)))
        self.assertEqual(cap.move(Point(p.x+30,p.y+8)),Point(530,288))
        # Crossing outside the alpha shape does not terminate a live capture.
        self.assertEqual(cap.move(Point(p.x-300,p.y+100)),Point(200,380))
        self.assertEqual(cap.finish(),'drag')
        self.assertIsNone(cap.finish())
        self.assertIsNone(cap.move(p))

    def test_missed_mouse_up_recovery_and_duplicate_event(self):
        cap=PointerCapture()
        self.assertFalse(cap.missing_release(False,12))
        cap.begin(Point(2,2),Point(3,3),0)
        self.assertFalse(cap.missing_release(False,.02))
        self.assertFalse(cap.missing_release(True,.05))
        cap.move(Point(20,20))
        self.assertFalse(cap.missing_release(False,.10))
        self.assertFalse(cap.missing_release(False,.112))
        self.assertTrue(cap.missing_release(False,.14))
        self.assertEqual(cap.finish(),'drag')
        self.assertFalse(cap.missing_release(False,.16))
        self.assertIsNone(cap.finish())

    def test_capture_only_local_and_each_double_click_is_one_gesture(self):
        cap=PointerCapture()
        for t in (0,0.2):
            self.assertTrue(cap.begin(self.displayed,self.displayed,t))
            self.assertEqual(cap.finish(),'click')
            self.assertIsNone(cap.finish())
        latch=RecentClick()
        latch.record(self.displayed,1.)
        self.assertTrue(latch.allows(Point(504,282),1.2,self.displayed,224.))
        self.assertFalse(latch.allows(Point(506,282),1.2,self.displayed,224.))
        self.assertFalse(latch.allows(self.displayed,1.4,self.displayed,224.))
        self.assertFalse(latch.allows(self.displayed,1.2,Point(900,280),224.))
        latch.clear()
        self.assertFalse(latch.allows(self.displayed,1.1,self.displayed,224.))

    def test_hidden_fullscreen_menu_always_release_overlay(self):
        self.assertTrue(pointer_gate(active=True,hit=False))
        self.assertTrue(pointer_gate(active=False,hit=True))
        self.assertFalse(pointer_gate(active=False,hit=False))
        for flags in ({'hidden':True},{'fullscreen':True},{'menu_open':True}):
            self.assertFalse(pointer_gate(active=True,hit=True,**flags))

    def test_drag_display_survives_same_window_and_transient_menu(self):
        a,b=Rect(0,0,800,600),Rect(800,0,900,600)
        w1,w2=Rect(30,0,700,550),Rect(810,0,800,500)
        self.assertTrue(retain_drag_display(b,w1,w1,[a,b]))
        self.assertTrue(retain_drag_display(b,w1,None,[a,b]))
        self.assertFalse(retain_drag_display(b,w1,w2,[a,b]))
        self.assertFalse(retain_drag_display(b,w1,w1,[a]))

    def test_maximized_nonfullscreen_idle_is_not_occluded(self):
        kwargs=dict(has_window=True,dragging=False,free_roam=False,
                    state='idle',attached=False,has_path=False,exploring=True,distance_home=0)
        self.assertFalse(wants_window_occlusion(**kwargs))
        self.assertTrue(wants_window_occlusion(**{**kwargs,'attached':True}))
        self.assertFalse(wants_window_occlusion(**{**kwargs,'attached':True,'dragging':True}))
        self.assertFalse(wants_window_occlusion(**{**kwargs,'attached':True,'free_roam':True}))
        self.assertTrue(wants_window_occlusion(**{**kwargs,'state':'climb','distance_home':50}))

    def test_fallback_keeps_whole_sprite_visible(self):
        screen=Rect(100,100,800,600)
        q=keep_sprite_visible(self.im,Point(895,698),screen,224.)
        l,t,r,b=self.im.getchannel('A').getbbox()
        self.assertLessEqual(q.x+(r-192)*224/384,screen.right)
        self.assertLessEqual(q.y+(b-192)*224/384,screen.bottom)
        self.assertGreaterEqual(q.x+(l-192)*224/384,screen.x)
        self.assertGreaterEqual(q.y+(t-192)*224/384,screen.y)

    def test_idle_reaches_two_minutes_despite_unchanged_samples(self):
        clock=IdleActivity(0.,Point(10,10))
        clock.observe_counts((1,2,3,4),0.)
        for second in range(1,122):
            clock.observe_pointer(Point(10,10),second)
            clock.observe_counts((1,2,3,4),second)
        self.assertEqual(clock.seconds(121.),121.)
        self.assertTrue(clock.observe_counts((1,2,3,5),121.1))
        self.assertAlmostEqual(clock.seconds(121.2),.1)
        clock.mark(130.)
        self.assertEqual(clock.seconds(130.),0.)

    def test_idle_cumulative_small_movement_and_counter_unavailability(self):
        clock=IdleActivity(0.,Point(0,0))
        clock.observe_counts((None,3,None),0.)
        self.assertFalse(clock.observe_pointer(Point(.8,0),10.))
        self.assertFalse(clock.observe_pointer(Point(1.6,0),11.))
        self.assertTrue(clock.observe_pointer(Point(2.1,0),12.))
        self.assertEqual(clock.seconds(13.),1.)
        self.assertFalse(clock.observe_counts((5,3,None),14.))
        self.assertTrue(clock.observe_counts((5,4,None),15.))
        self.assertEqual(clock.seconds(16.),1.)



# Stub native classes only to run the actual Controller glue on Linux/CI.
# These tests prove orchestration; they cannot substitute for a Mac smoke test.
class NativeGlueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import importlib.util
        import sys
        from pathlib import Path
        from types import ModuleType,SimpleNamespace
        from unittest.mock import patch
        objc=ModuleType('objc')
        objc.python_method=lambda f:f
        objc.typedSelector=lambda signature:lambda f:f
        appkit=ModuleType('AppKit')
        appkit.NSPanel=type('NSPanel',(),{})
        appkit.NSImageView=type('NSImageView',(),{})
        appkit.NSEvent=SimpleNamespace(pressedMouseButtons=lambda:0)
        foundation=ModuleType('Foundation')
        for name in ('NSObject','NSTimer','NSData','NSUserDefaults'):
            setattr(foundation,name,type(name,(),{}))
        quartz=ModuleType('Quartz')
        for name in ('CGWindowListCopyWindowInfo','kCGWindowListOptionOnScreenOnly',
                     'kCGWindowListExcludeDesktopElements','kCGNullWindowID',
                     'CGEventSourceSecondsSinceLastEventType','kCGEventKeyDown',
                     'CGEventSourceCounterForEventType','kCGEventSourceStateHIDSystemState',
                     'kCGEventLeftMouseDown','kCGEventRightMouseDown',
                     'kCGEventOtherMouseDown','kCGEventScrollWheel'):
            setattr(quartz,name,lambda *a:0)
        path=Path(__file__).resolve().parents[1]/'mochi'/'app.py'
        spec=importlib.util.spec_from_file_location('mochi._native_glue_test',path)
        cls.native=importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{'objc':objc,'AppKit':appkit,'Foundation':foundation,'Quartz':quartz}):
            spec.loader.exec_module(cls.native)

    def setUp(self):
        import time
        from collections import OrderedDict
        from types import SimpleNamespace
        from mochi.engine import Gecko,Pose
        self.c=self.native.Controller()
        c=self.c
        c.primary_top=600
        c.active_screens=[Rect(0,0,900,600)]
        c.engine=Gecko(c.active_screens[0],seed=2)
        c.engine.pose=Pose(Point(380,280),'idle')
        c.render_point=Point(420,280)
        c.render_offset=Point(40,0)
        c.hidden=c.fullscreen_window=c.fullscreen_hidden=c.menu_tracking=c.animation_faulted=False
        c.panel_accepting=False
        c.pointer=PointerCapture()
        c.recent_click=RecentClick()
        c.activity=IdleActivity(time.monotonic())
        c.key_counter=0;c.last_key_age=None
        c.manual_screen=c.manual_front_window=None;c.cached_window=None
        c.current_key=None;c.transition_from=None;c.last_visual_state=None
        c.native_origin=None;c.habitat_panel=None;c.habitat_view=None;c.habitat_key=None
        c.start_time=time.monotonic()
        c.image_cache=OrderedDict()
        c.skin='leopard'
        self.images=[]
        c.view=SimpleNamespace(setImage_=lambda im:self.images.append(im))
        self.ignore=[]
        self.positions=[]
        c.panel=SimpleNamespace(
            setIgnoresMouseEvents_=lambda ignored:self.ignore.append(ignored),
            convertPointToScreen_=lambda p:p,
            setFrameOrigin_=lambda origin:self.positions.append(origin))
        c.make_nsimage=lambda im: im
        im=Image.new('RGBA',(384,384))
        ImageDraw.Draw(im).ellipse((150,145,250,250),fill=(60,150,80,255))
        c.hit_region=SpriteHitRegion(im,224)
        c.current_sprite=im
        self.defaults={}
        c.defaults=SimpleNamespace(setDouble_forKey_=lambda value,key:self.defaults.__setitem__(key,value))
        self.pointer=Point(430,270)
        self.native.cursor=lambda primary_top:self.pointer
        self.actual_render=c.render
        # Preserve actual Controller position logic, but don't require native
        # graphics during the gesture test.
        c.render=lambda pose,now:c.positionPanel(pose.point)

    def event(self,point):
        from types import SimpleNamespace
        return SimpleNamespace(locationInWindow=lambda:SimpleNamespace(x=point.x,y=600-point.y))

    def test_actual_controller_drag_and_release_from_rendered_center(self):
        self.c.beginDrag(self.event(self.pointer))
        self.assertTrue(self.c.pointer.active)
        self.assertTrue(self.c.panel_accepting)
        self.pointer=Point(450,280)
        self.c.drag(self.event(self.pointer))
        self.assertEqual(self.c.engine.pose.point,Point(440,290))
        self.pointer=Point(470,300)
        self.c.endDrag(self.event(self.pointer))
        self.assertFalse(self.c.pointer.active)
        self.assertFalse(self.c.engine.dragged)
        self.assertEqual(self.c.engine.home(),Point(460,310))
        self.assertEqual(self.defaults['MochiHomeX'],460.)
        self.assertEqual(self.defaults['MochiHomeY'],310.)

    def test_native_lift_shake_dizzy_and_held_frame_updates(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import patch
        c=self.c
        frames=[]
        fake=SimpleNamespace(
            held_pet=lambda skin,*values,**kw:(frames.append(('held',values,kw.get('dizziness'))) or Image.new('RGBA',(384,384))),
            dizzy_pet=lambda skin,phase,**kw:(frames.append(('dizzy',phase,kw.get('dizziness'))) or Image.new('RGBA',(384,384))),
            held_anchor=lambda skin:(174,102))
        with patch.dict(sys.modules,{'mochi.held_pet':fake}):
            c.render=self.actual_render
            with patch.object(self.native.time,'monotonic',return_value=10.):
                c.beginDrag(self.event(self.pointer))
            self.assertFalse(c.pointer.moved)
            self.assertEqual(frames,[])
            for i,x in enumerate((470,430,470,430,470),1):
                self.pointer=Point(x,270)
                with patch.object(self.native.time,'monotonic',return_value=10+i*.05):
                    c.drag(self.event(self.pointer))
            self.assertTrue(c.lift_gesture.shaken)
            self.assertTrue(c.engine.dragged)
            self.assertIsNone(frames[0][2])  # ordinary lift does not show stars
            self.assertIsNotNone(frames[-1][2])  # visibly dizzy before release
            before=len(frames)
            c.render(c.engine.pose,10.33)
            self.assertEqual(len(frames),before+1)
            self.assertEqual(frames[-1][0],'held')
            self.assertEqual(len(frames[-1][1]),7)
            self.assertGreater(frames[-1][1][5],.2)  # struggle follows actual shake
            before_release=frames[-1][2]
            self.assertGreater(before_release[1],.5)
            # Fixed grip remains at current actual pointer while held.
            self.assertAlmostEqual(c.render_point.x+(174-192)*224/384,self.pointer.x,delta=1.)
            self.assertAlmostEqual(c.render_point.y+(102-192)*224/384,self.pointer.y,delta=1.)
            with patch.object(self.native.time,'monotonic',return_value=10.36):
                c.endDrag(self.event(self.pointer))
            self.assertFalse(c.pointer.active)
            self.assertFalse(c.engine.dragged)
            self.assertEqual(c.engine.home(),Point(460,280))
            self.assertEqual(frames[-1][0],'held')
            settling=frames[-1][2]
            self.assertGreater(settling[0],before_release[0])
            self.assertAlmostEqual(settling[1],before_release[1],delta=.15)
            c.render(c.engine.pose,10.55)
            self.assertEqual(frames[-1][0],'dizzy')
            self.assertGreater(frames[-1][2][0],settling[0])
            self.assertAlmostEqual(frames[-1][2][1],settling[1],delta=.15)
            self.assertEqual(c.engine.click_count,0)
            c.finishDrag(cancel=True)
            self.assertIsNone(c.lift_gesture.dizzy_at)

    def test_native_real_lift_art_returns_to_rest(self):
        from unittest.mock import patch
        c=self.c;c.render=self.actual_render
        with patch.object(self.native.time,'monotonic',return_value=20.):
            c.beginDrag(self.event(self.pointer))
        self.pointer=Point(460,280)
        with patch.object(self.native.time,'monotonic',return_value=20.1):
            c.drag(self.event(self.pointer))
        c.render(c.engine.pose,20.3)
        self.assertIsNotNone(c.hit_region.bounds)
        self.assertGreater(c.render_offset.y,5.)
        with patch.object(self.native.time,'monotonic',return_value=20.31):
            c.endDrag(self.event(self.pointer))
        self.assertEqual(c.engine.home(),Point(450,290))
        c.render(c.engine.pose,20.5)
        self.assertEqual(c.render_offset,Point(0,0))
        self.assertEqual(c.render_point,c.engine.home())

    def test_fast_local_drag_moves_panel_without_rebuilding_each_image(self):
        from unittest.mock import patch
        c=self.c;renders=[]
        c.render=lambda pose,now:(renders.append(now),c.positionPanel(pose.point))
        with patch.object(self.native.time,'monotonic',return_value=10.):
            c.beginDrag(self.event(self.pointer))
        for when,x in ((10.05,450),(10.055,455),(10.06,460)):
            self.pointer=Point(x,270)
            with patch.object(self.native.time,'monotonic',return_value=when):
                c.drag(self.event(self.pointer))
        self.assertEqual(len(renders),1)
        self.assertEqual(c.render_point,Point(450,280))
        self.assertEqual(c.engine.pose.point,c.render_point)
        self.pointer=Point(470,270)
        with patch.object(self.native.time,'monotonic',return_value=10.08):
            c.endDrag(self.event(self.pointer))
        self.assertEqual(c.engine.home(),Point(460,280))
        self.assertFalse(c.pointer.active)

    def test_delayed_local_event_uses_its_global_position_not_moved_panel(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import patch
        c=self.c
        local=SimpleNamespace(CGEvent=lambda:'local',locationInWindow=lambda:SimpleNamespace(x=20,y=20))
        quartz=SimpleNamespace(CGEventGetLocation=lambda e:SimpleNamespace(x=430,y=270))
        # Panel has been moved by an unrelated animation tick after the
        # event was queued; the previous conversion would return this drift.
        c.panel.convertPointToScreen_=lambda _:SimpleNamespace(x=480,y=350)
        with patch.dict(sys.modules,{'Quartz':quartz}):
            self.assertEqual(c.eventPoint(local),Point(430,270))

    def test_real_mouse_only_interrupts_idle_action_and_renders_mouse_prop(self):
        from mochi.key_feedback import PhysicalFeedback,LocalKeyReader,MouseMotion
        from mochi.engine import Pose
        from unittest.mock import patch
        c=self.c;c.show_keycaps=True;c.engine.set_home(c.engine.pose.point)
        c.key_reader=LocalKeyReader(lambda _:False,lambda:True,lambda:False)
        c.key_feedback=PhysicalFeedback();c.mouse_motion=MouseMotion()
        c.engine.pose=Pose(c.engine.home(),'idle_scan',phase=.5)
        c.engine.idle_action='idle_scan'
        c.read_pointer_counts=lambda:(10,20,0,0)
        c.read_key_count=lambda:0
        self.pointer=Point(700,300)
        c.sample_key_feedback(10.)
        self.pointer=Point(720,310)
        c.sample_key_feedback(10.02)
        self.assertIsNotNone(c.mouse_motion.target(10.02))
        with patch.object(self.native.time,'monotonic',return_value=10.03):
            c.detect_typing(.02)
        pose=c.engine.update(.02,0.,mouse=self.pointer)
        self.assertEqual(pose.state,'keyboard')
        self.assertEqual(c.engine.tap_index,0)
        self.assertFalse(c.key_feedback.active)
        self.actual_render(pose,10.03)
        self.assertIn('MOTION',c.visible_keycaps)
        self.assertTrue(all(not isinstance(k,int) for k in c.visible_keycaps))
        self.assertIsNone(c.engine.idle_action)
        self.assertEqual(c.engine.pose.point,c.engine.home())

    def test_mouse_sample_survives_visual_gate_until_return_home_and_focus(self):
        from mochi.key_feedback import PhysicalFeedback,LocalKeyReader,MouseMotion
        from mochi.engine import Pose,Mode
        from unittest.mock import patch
        c=self.c;c.show_keycaps=True
        c.key_reader=LocalKeyReader(lambda _:False,lambda:True,lambda:False)
        c.key_feedback=PhysicalFeedback();c.mouse_motion=MouseMotion()
        c.engine.set_home(c.engine.pose.point)
        home=c.engine.home()
        c.engine.pose=Pose(Point(home.x+100,home.y),'walk')
        c.read_pointer_counts=lambda:(10,20,0,0);c.read_key_count=lambda:0
        self.pointer=Point(700,300)
        c.sample_key_feedback(30.)
        self.pointer=Point(740,315)
        c.sample_key_feedback(30.04)
        self.assertIsNotNone(c.mouse_motion.target(30.04))
        self.assertEqual(c.mouse_feedback_reason(self.pointer),'未到休息点')
        with patch.object(self.native.time,'monotonic',return_value=30.05):
            c.detect_typing(.02)
        self.assertLess(c.engine.keyboard_until,c.engine.clock)
        # Simulate the actual portal's arrival. There is no second cursor
        # event; recent real motion is still recognized at the first rest frame.
        c.engine.pose=Pose(home,'idle')
        c.engine.mode=Mode.FOCUS
        with patch.object(self.native.time,'monotonic',return_value=30.15):
            c.detect_typing(.02)
        pose=c.engine.update(.02,0.,mouse=self.pointer)
        self.assertEqual(pose.state,'keyboard')
        self.actual_render(pose,30.15)
        self.assertIn('MOTION',c.visible_keycaps)
        self.assertEqual(c.engine.tap_index,0)
        c.engine.mode=Mode.FOLLOW;c.engine.pose=Pose(home,'idle')
        self.assertIn('跟随',c.mouse_feedback_reason(self.pointer))
        c.engine.pose=Pose(home,'keyboard')
        self.assertEqual(c.mouse_feedback_reason(self.pointer),'可显示')

    def test_mouse_self_test_reports_actual_movement_and_both_button_counts(self):
        from mochi.key_feedback import LocalKeyReader
        c=self.c;c.show_keycaps=True
        c.key_reader=LocalKeyReader(lambda _:False,lambda:True,lambda:False)
        c.engine.set_home(c.engine.pose.point)
        p=[Point(700,300)];counts=[10,20,0,0]
        c.mouse_snapshot=lambda:(p[0],0,tuple(counts))
        c.mouse_probe_until=45.;c.mouse_probe_seen=(False,False,False)
        c.mouse_probe_previous=None
        c.sample_mouse_probe(40.)
        p[0]=Point(710,300);counts[0]+=1
        c.sample_mouse_probe(41.)
        self.assertIn('移动 ✓ 左键 ✓ 右键 —',c.mouse_probe_result)
        counts[1]+=1
        c.sample_mouse_probe(45.)
        self.assertIn('移动 ✓ 左键 ✓ 右键 ✓',c.mouse_probe_result)
        self.assertIsNone(c.mouse_probe_until)
        self.assertIsNone(c.mouse_probe_previous)

    def test_real_short_external_clicks_are_distinct_and_expire(self):
        from mochi.key_feedback import PhysicalFeedback,LocalKeyReader,MouseMotion
        from mochi.engine import Pose
        from unittest.mock import patch
        c=self.c;c.show_keycaps=True;c.engine.set_home(c.engine.pose.point)
        c.key_reader=LocalKeyReader(lambda _:False,lambda:True,lambda:False)
        c.key_feedback=PhysicalFeedback();c.mouse_motion=MouseMotion()
        c.engine.pose=Pose(c.engine.home(),'settle')
        counts=[10,20,0,0]
        c.read_pointer_counts=lambda:tuple(counts)
        c.read_key_count=lambda:0
        self.pointer=Point(700,300)
        c.sample_key_feedback(20.)
        counts[0]+=1
        c.sample_key_feedback(20.02)
        self.assertEqual(c.mouse_motion.displayed_buttons(20.02),('LMB',))
        with patch.object(self.native.time,'monotonic',return_value=20.03):
            c.detect_typing(.02)
        self.assertGreater(c.engine.keyboard_until,c.engine.clock)
        counts[1]+=1
        c.sample_key_feedback(20.15)
        self.assertEqual(c.mouse_motion.displayed_buttons(20.15),('RMB',))
        self.assertEqual(c.mouse_motion.displayed_buttons(20.24),())
        # A real click on the animal remains a pet interaction, never a
        # decorative mouse action or accidental keyboard cap.
        self.pointer=c.render_point
        counts[0]+=1
        c.sample_key_feedback(20.3)
        self.assertEqual(c.mouse_motion.displayed_buttons(20.3),())
        self.assertIsNone(c.mouse_motion.target(20.3))
        self.assertFalse(c.key_feedback.active)

    def test_native_no_fake_typing_when_physical_input_unavailable(self):
        from mochi.key_feedback import PhysicalFeedback,LocalKeyReader
        c=self.c;c.show_keycaps=True
        c.key_reader=LocalKeyReader(lambda _:False,lambda:False,lambda:False)
        c.key_feedback=PhysicalFeedback()
        c.read_key_count=lambda:25
        c.detect_typing(.02)
        self.assertLess(c.engine.keyboard_until,c.engine.clock)
        self.assertEqual(c.engine.tap_index,0)
        self.assertFalse(c.key_feedback.active)

    def test_native_probe_reads_fixed_a_only_and_never_normal_key_scan(self):
        from mochi.key_feedback import PhysicalFeedback,LocalKeyReader
        c=self.c;c.show_keycaps=True
        calls=[]
        q=lambda code:calls.append(code) or code==0
        c.key_reader=LocalKeyReader(q,lambda:True,lambda:False,q)
        c.key_feedback=PhysicalFeedback()
        c.keyboard_probe_until=15.;c.keyboard_probe_seen=(False,False)
        c.sample_key_feedback(11.)
        self.assertEqual(calls,[0,0])
        self.assertEqual(c.keyboard_probe_seen,(True,True))
        self.assertFalse(c.key_feedback.active)
        c.sample_key_feedback(15.)
        self.assertEqual(calls,[0,0,0,0])
        self.assertIsNone(c.keyboard_probe_until)
        self.assertIn('HID ✓',c.keyboard_probe_result)
        self.assertFalse(c.key_feedback.active)

    def test_first_run_onboarding_only_requests_on_affirmative_app_choice(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from mochi.key_feedback import LocalKeyReader,PhysicalFeedback
        c=self.c;c.show_keycaps=True;c.key_feedback=PhysicalFeedback()
        c.key_reader=LocalKeyReader(lambda _:False,lambda:False,lambda:False)
        c.keyboard_bundle_identity=lambda:('/tmp/MochiGecko.app','com.mochigecko.desktop','1',True)
        saved={};buttons=[];requests=[];dialogs=[];result=[1001]
        c.defaults=SimpleNamespace(boolForKey_=lambda k:saved.get(k,False),
            setBool_forKey_=lambda value,k:saved.__setitem__(k,value))
        c.requestKeyboardAccess_=lambda _:requests.append(True)
        alert=SimpleNamespace(setMessageText_=lambda text:dialogs.append(text),
            setInformativeText_=lambda text:None,addButtonWithTitle_=lambda title:buttons.append(title),
            runModal=lambda:result[0])
        fake_app=SimpleNamespace(sharedApplication=lambda:SimpleNamespace(activateIgnoringOtherApps_=lambda _:None))
        fake_alert=SimpleNamespace(alloc=lambda:SimpleNamespace(init=lambda:alert))
        with patch.multiple(self.native.A,NSAlert=fake_alert,NSApplication=fake_app,
                            NSAlertFirstButtonReturn=1000,create=True):
            # Decline leaves the app usable and the question won't reappear.
            self.assertTrue(c.maybeKeyboardOnboarding())
            self.assertEqual(buttons,['授予输入监控','暂时不用'])
            self.assertEqual(requests,[])
            self.assertFalse(c.menu_tracking)
            self.assertFalse(c.maybeKeyboardOnboarding())
            self.assertEqual(len(dialogs),1)
            # Fresh app settings: actual affirmative click requests once.
            saved.clear();result[0]=1000
            self.assertTrue(c.maybeKeyboardOnboarding())
            self.assertEqual(requests,[True])
            self.assertFalse(c.maybeKeyboardOnboarding())

    def test_first_run_no_onboarding_for_unbundled_disabled_secure_or_granted(self):
        from types import SimpleNamespace
        from mochi.key_feedback import LocalKeyReader
        c=self.c;saved={}
        c.defaults=SimpleNamespace(boolForKey_=lambda k:saved.get(k,False),
            setBool_forKey_=lambda value,k:saved.__setitem__(k,value))
        c.show_keycaps=True
        c.keyboard_bundle_identity=lambda:('', '', '',False)
        c.key_reader=LocalKeyReader(lambda _:False,lambda:False,lambda:False)
        self.assertFalse(c.maybeKeyboardOnboarding())
        self.assertFalse(saved)
        c.keyboard_bundle_identity=lambda:('/tmp/MochiGecko.app','com.mochigecko.desktop','1',True)
        c.show_keycaps=False
        self.assertFalse(c.maybeKeyboardOnboarding())
        c.show_keycaps=True
        c.key_reader=LocalKeyReader(lambda _:False,lambda:False,lambda:True)
        self.assertFalse(c.maybeKeyboardOnboarding())
        c.key_reader=LocalKeyReader(lambda _:False,lambda:True,lambda:False)
        self.assertFalse(c.maybeKeyboardOnboarding())
        self.assertTrue(saved['MochiInputOnboardingShown'])

    def test_native_secure_input_clears_current_geometry_and_markers(self):
        from mochi.key_feedback import PhysicalFeedback,LocalKeyReader,MouseMotion,PawMotion
        c=self.c;c.show_keycaps=True
        c.key_reader=LocalKeyReader(lambda _:True,lambda:True,lambda:True)
        c.key_feedback=PhysicalFeedback()
        c.key_feedback.observe({36},10.)
        c.mouse_motion=MouseMotion();c.mouse_motion.observe(100,100,10.);c.mouse_motion.observe(125,125,10.01)
        c.paw_motion=PawMotion();c.paw_motion.seek('leopard',((100,200),None),((145,169),(207,170)),10.)
        c.visible_keycaps=(36,)
        c.sample_key_feedback(10.02)
        self.assertEqual(c.visible_keycaps,())
        self.assertFalse(c.key_feedback.active)
        self.assertIsNone(c.paw_motion.points)
        self.assertIsNone(c.mouse_motion.target(10.02))

    def test_native_held_enter_does_not_alternate_paw(self):
        from mochi.key_feedback import PhysicalFeedback,LocalKeyReader
        from unittest.mock import patch
        c=self.c;c.show_keycaps=True;c.engine.set_home(c.engine.pose.point)
        c.key_reader=LocalKeyReader(lambda code:code==36,lambda:True,lambda:False)
        c.key_feedback=PhysicalFeedback()
        c.key_feedback.observe({36},10.)
        for i in range(5):
            c.read_key_count=lambda:10+i
            with patch.object(self.native.time,'monotonic',return_value=10+i*.2):
                c.detect_typing(.02)
            self.assertGreater(c.engine.keyboard_until,c.engine.clock)
            self.assertEqual(c.engine.tap_index,1)
            self.assertEqual(c.key_feedback.active,frozenset({36}))

    def test_actual_controller_lost_release_recovers_once(self):
        import time
        self.c.beginDrag(self.event(self.pointer))
        self.pointer=Point(455,285)
        self.c.drag(self.event(self.pointer))
        self.assertTrue(self.c.pointer.active)
        now=time.monotonic()
        self.c.pointer.started=now-1
        self.c.pointer.missing_since=now-.1
        self.c.pointerTick_(None)
        self.assertFalse(self.c.pointer.active)
        self.assertFalse(self.c.engine.dragged)
        home=self.c.engine.home()
        clicks=self.c.engine.click_count
        self.c.endDrag(self.event(self.pointer))
        self.assertEqual(self.c.engine.home(),home)
        self.assertEqual(self.c.engine.click_count,clicks)

    def test_actual_controller_doubleclick_latch(self):
        self.c.beginDrag(self.event(self.pointer))
        self.c.endDrag(self.event(self.pointer))
        self.assertEqual(self.c.engine.click_count,1)
        # First hop can momentarily move away from the original pixel.
        self.c.hit_region=SpriteHitRegion(Image.new('RGBA',(384,384)),224)
        self.c.update_hit_test(self.pointer)
        self.assertTrue(self.c.panel_accepting)
        self.c.beginDrag(self.event(self.pointer))
        self.c.endDrag(self.event(self.pointer))
        self.assertEqual(self.c.engine.click_count,2)
        self.pointer=Point(460,270)
        self.c.update_hit_test(self.pointer)
        self.assertFalse(self.c.panel_accepting)

    def test_actual_controller_menu_cancels_capture_without_clicking(self):
        self.c.beginDrag(self.event(self.pointer))
        self.pointer=Point(450,280)
        self.c.drag(self.event(self.pointer))
        self.c.menuWillOpen_(None)
        self.assertFalse(self.c.pointer.active)
        self.assertFalse(self.c.engine.dragged)
        self.assertFalse(self.c.panel_accepting)
        self.assertEqual(self.c.engine.click_count,0)
        self.c.menuDidClose_(None)
        self.assertFalse(self.c.menu_tracking)

    def test_desktop_preview_is_explicit_and_does_not_fake_idle(self):
        from unittest.mock import patch
        calls=[]
        self.c.startAnimationTimer=lambda:calls.append('timer')
        self.c.rebuildMenu=lambda:calls.append('menu')
        before=self.c.activity.last_activity
        with patch.object(self.c.engine,'preview_desktop',return_value=True,create=True) as preview:
            self.c.previewDesktop_(None)
            preview.assert_called_once_with()
            self.c.fullscreen_window=True
            self.c.previewDesktop_(None)
            preview.assert_called_once_with()
        self.assertEqual(self.c.activity.last_activity,before)
        self.assertEqual(calls,['timer','menu'])

    def test_habitat_native_panel_position_updates_only_for_world_anchor(self):
        from types import SimpleNamespace
        from mochi.engine import Pose
        c=self.c;frames=[];images=[];shown=[];hidden=[]
        c.habitat_panel=SimpleNamespace(setFrame_display_=lambda frame,display:frames.append(frame),
            orderFrontRegardless=lambda:shown.append(True),orderOut_=lambda _:hidden.append(True))
        c.habitat_view=SimpleNamespace(setImage_=lambda im:images.append(im),setFrame_=lambda frame:None)
        anchor=Point(450,280)
        for i in range(40):
            c.renderHabitat(anchor)
            c.positionPanel(Point(400+i*.5,280-i*.5))
        self.assertEqual(len(frames),1)
        self.assertEqual(len(images),1)
        self.assertEqual(len(shown),1)
        c.renderHabitat(None);c.renderHabitat(None)
        self.assertEqual(len(hidden),1)

    def test_stationary_native_panel_does_not_repeat_position_update(self):
        c=self.c
        c.panel.backingScaleFactor=lambda:2.
        for i in range(-10,11):
            c.positionPanel(Point(420+i*.01,280-i*.01))
        self.assertEqual(len(self.positions),1)
        self.assertEqual(c.render_point,Point(420,280))

    def test_actual_render_no_space_keeps_visible_alpha(self):
        from unittest.mock import patch
        from mochi.engine import Pose,Mode
        self.c.engine.set_mode(Mode.ROAM)
        self.c.engine.attached=True
        self.c.cached_window=Rect(0,0,900,600)
        self.c.render=self.actual_render
        pose=Pose(Point(895,590),'idle')
        with patch.object(self.native,'fit_outside_window',return_value=None):
            self.c.render(pose,self.c.start_time+.1)
        self.assertIsNotNone(self.c.hit_region.bounds)
        self.assertTrue(self.images)
        bbox=self.c.current_sprite.getchannel('A').getbbox()
        self.assertLessEqual(self.c.render_point.x+(bbox[2]-192)*224/384,900)
        self.assertLessEqual(self.c.render_point.y+(bbox[3]-192)*224/384,600)


if __name__=='__main__':unittest.main()
