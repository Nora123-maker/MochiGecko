"""Privacy and physical keyboard/mouse response regressions, no native access."""
from __future__ import annotations
import unittest
from unittest.mock import patch
from PIL import Image
from mochi.key_feedback import (PhysicalFeedback,LocalKeyReader,KEY_LABELS,MOUSE_ANCHOR,
                                key_labels,paw_for_codes,mouse_labels,draw_feedback,keycap_boxes,demo_sample,DEMO_DURATION,MouseMotion,PawMotion)
from mochi.engine import Point,Pose
from mochi.sprites import compose_pose


class KeyboardStateTests(unittest.TestCase):
    def test_ansi_positions_are_labels_not_text(self):
        self.assertEqual(key_labels({0,36,51,56}),('A','Enter','Backspace','Shift'))
        self.assertEqual(key_labels({0,54,55}),('A','Cmd'))
        self.assertEqual(mouse_labels(7),('LMB','RMB','MMB'))
        self.assertNotIn('ß',KEY_LABELS.values())
        self.assertEqual(paw_for_codes({0,60}),0) # Right Shift doesn't steal A
        self.assertEqual(paw_for_codes({36,56}),1)
        self.assertEqual(paw_for_codes({0,36}),2)

    def test_held_enter_remains_enter_and_same_paw(self):
        k=PhysicalFeedback();k.observe({36},1.)
        self.assertEqual(k.displayed(1.),('Enter',))
        self.assertEqual(k.pulse(1.),(True,1))
        self.assertEqual(k.pulse(1.15),(False,1))
        pulses=0
        for i in range(1,31):
            t=1.4+i*.045
            k.observe({36},t)
            fired,side=k.pulse(t,aggregate_delta=1)
            self.assertEqual(side,1)
            self.assertEqual(k.displayed(t),('Enter',))
            pulses+=int(fired)
        self.assertEqual(pulses,0)
        k.observe(set(),3.)
        self.assertEqual(k.displayed(3.),())
        self.assertEqual(k.pulse(3.),(False,None))

    def test_short_tap_stays_at_most_85ms_from_sample(self):
        k=PhysicalFeedback();k.observe({0},2.)
        k.observe(set(),2.01)
        self.assertEqual(k.displayed(2.05),('A',))
        self.assertEqual(k.pulse(2.06),(True,0))
        self.assertEqual(k.displayed(2.086),())
        self.assertFalse(k.sample)
        self.assertFalse(k.pending)

    def test_different_letters_replace_not_append(self):
        k=PhysicalFeedback()
        for t,c,expected in ((1.,0,'A'),(1.12,32,'U'),(1.3,46,'M')):
            k.observe({c},t)
            self.assertEqual(k.displayed(t),(expected,))
            self.assertEqual(k.sample,frozenset({c}))
            k.pulse(t)
            k.observe(set(),t+.02)
        self.assertEqual(k.displayed(1.40),())
        self.assertFalse(k.sample)
        self.assertFalse(k.active)

    def test_simultaneous_left_right_and_modifier(self):
        k=PhysicalFeedback();k.observe({0,36,56},1.)
        self.assertEqual(k.displayed(1.),('A','Enter','Shift'))
        self.assertEqual(k.pulse(1.),(True,2))
        k.observe({36,56},1.1)
        self.assertEqual(k.displayed(1.1),('Enter','Shift'))
        self.assertEqual(k.pulse(1.11),(False,1))

    def test_modifier_only_not_fake_repeated_typing(self):
        k=PhysicalFeedback();k.observe({56},1)
        self.assertEqual(k.pulse(1),(True,0))
        self.assertEqual(k.pulse(3),(False,0))
        self.assertEqual(k.displayed(3),('Shift',))

    def test_generic_fallback_has_no_invented_character(self):
        k=PhysicalFeedback();k.observe({36},1.)
        k.observe(None,1.01,'blocked')
        self.assertEqual(k.displayed(1.01),())
        self.assertFalse(k.sample)
        self.assertEqual(k.pulse(1.01,5),(False,None))
        k.observe(set(),1.02,'live')
        self.assertEqual(k.pulse(1.02,1),(False,None))
        self.assertEqual(k.displayed(1.02),())

    def test_no_key_reads_when_unavailable_denied_secure_or_disabled(self):
        calls=[]
        state=lambda c:calls.append(c) or c==36
        for reader,physical,expected in (
            (LocalKeyReader(state,lambda:True,None),True,'blocked'),
            (LocalKeyReader(state,lambda:False,lambda:False),True,'blocked'),
            (LocalKeyReader(state,lambda:True,lambda:True),True,'secure'),
            (LocalKeyReader(state,lambda:True,lambda:None),True,'blocked'),
            (LocalKeyReader(state,lambda:True,lambda:False),False,'blocked'),
        ):
            self.assertEqual(reader.read(physical),(expected,None))
        self.assertEqual(calls,[])

    def test_recheck_during_security_transition_discards_keys(self):
        security=iter((False,True))
        r=LocalKeyReader(lambda c:c==36,lambda:True,lambda:next(security))
        self.assertEqual(r.read(),('secure',None))

    def test_combined_session_fallback_when_hid_empty_or_failed(self):
        def broken(_):raise RuntimeError('HID failed')
        for hid in (lambda _:False,broken):
            r=LocalKeyReader(hid,lambda:True,lambda:False,lambda c:c==36)
            self.assertEqual(r.read(),('live',frozenset({36})))
        r=LocalKeyReader(lambda c:c==0,lambda:True,lambda:False,lambda c:c==36)
        self.assertEqual(r.read(),('live',frozenset({0})))
        r=LocalKeyReader(broken,lambda:True,lambda:False,broken)
        self.assertEqual(r.read(),('blocked',None))

    def test_session_fallback_never_bypasses_denied_permission(self):
        calls=[]
        q=lambda c:calls.append(c) or c==0
        r=LocalKeyReader(q,lambda:False,lambda:False,q)
        self.assertEqual(r.read(),('blocked',None))
        self.assertEqual(r.probe_a(),('permission-missing',None,None))
        self.assertEqual(calls,[])

    def test_opt_in_a_probe_reads_only_a_and_rechecks_security(self):
        calls=[]
        r=LocalKeyReader(lambda c:calls.append(('HID',c)) or False,lambda:True,lambda:False,
                         lambda c:calls.append(('SESSION',c)) or c==0)
        self.assertEqual(r.probe_a(),('available',False,True))
        self.assertEqual(calls,[('HID',0),('SESSION',0)])
        secure=iter((False,True))
        r=LocalKeyReader(lambda c:True,lambda:True,lambda:next(secure),lambda c:True)
        self.assertEqual(r.probe_a(),('secure-active',None,None))

    def test_request_only_explicit_own_bundle_and_no_request_when_granted(self):
        calls=[];granted=[False]
        def ask():
            calls.append(True);granted[0]=True
        r=LocalKeyReader(lambda _:False,lambda:granted[0],lambda:False,request=ask)
        self.assertEqual(r.request_access(False),'app-required')
        self.assertEqual(calls,[])
        self.assertEqual(r.request_access(True),'granted')
        self.assertEqual(r.request_access(True),'already-granted')
        self.assertEqual(calls,[True])
        r=LocalKeyReader(lambda _:False,lambda:False,lambda:True,request=ask)
        self.assertEqual(r.request_access(True),'security-blocked')
        self.assertEqual(calls,[True])

    def test_mac_reader_wires_distinct_quartz_state_ids_without_prompt(self):
        import ctypes,sys
        from types import SimpleNamespace
        from mochi.key_feedback import mac_key_reader
        queries=[];requests=[]
        quartz=SimpleNamespace(kCGEventSourceStateHIDSystemState=1,
            kCGEventSourceStateCombinedSessionState=0,
            CGEventSourceKeyState=lambda state,c:queries.append((state,c)) or (state==0 and c==36),
            CGPreflightListenEventAccess=lambda:True,
            CGRequestListenEventAccess=lambda:requests.append(True))
        secure=lambda:False
        with patch.dict(sys.modules,{'Quartz':quartz}), patch.object(ctypes,'CDLL',return_value=SimpleNamespace(IsSecureEventInputEnabled=secure)):
            r=mac_key_reader()
            self.assertEqual(r.read(),('live',frozenset({36})))
            self.assertIn((1,36),queries)
            self.assertIn((0,36),queries)
            self.assertEqual(requests,[])

    def test_secure_clear_and_wait_for_release(self):
        k=PhysicalFeedback();k.observe({36},1.)
        k.observe(None,1.01,'secure')
        self.assertFalse(k.sample);self.assertEqual(k.pulse(1.02,5),(False,None))
        self.assertEqual(k.displayed(1.02),())
        k.observe({36},1.1,'live')
        self.assertEqual(k.status,'secure')
        self.assertEqual(k.displayed(1.1),())
        k.observe(set(),1.2,'live')
        k.observe({0},1.3,'live')
        self.assertEqual(k.displayed(1.3),('A',))

    def test_painted_frame_is_separate_no_label_cache(self):
        im=compose_pose('leopard',Pose(Point(0,0),'keyboard'),1)
        before=im.tobytes()
        a=draw_feedback(im,('A',))
        b=draw_feedback(im,('Enter',),('LMB',))
        self.assertEqual(im.tobytes(),before)
        self.assertIsNot(a,im);self.assertNotEqual(a.tobytes(),b.tobytes())
        # Actual changed pixels are on A's physical ANSI cap; nothing in
        # the animal head/body area above the board is repainted.
        self.assertEqual(a.crop((0,0,384,169)).tobytes(),im.crop((0,0,384,169)).tobytes())
        from PIL import ImageChops
        diff=ImageChops.difference(a.convert('RGB'),im.convert('RGB')).getbbox()
        l,t,r,bottom=keycap_boxes()[0]
        self.assertGreaterEqual(diff[0],int(l)-4)
        self.assertGreaterEqual(diff[1],int(t)-4)
        self.assertLessEqual(diff[2],int(r)+5)
        self.assertLessEqual(diff[3],int(bottom)+5)
        self.assertIs(draw_feedback(im),im)

    def test_physical_board_positions_distinct_modifiers_and_enter(self):
        boxes=keycap_boxes()
        self.assertGreater(boxes[0][0],boxes[36][0])
        self.assertGreater(boxes[56][0],boxes[60][0])
        self.assertNotEqual(boxes[55],boxes[54])
        self.assertGreater(boxes[36][2]-boxes[36][0],boxes[0][2]-boxes[0][0])
        self.assertEqual(boxes[0][1],boxes[36][1])
        self.assertLess(boxes[49][1],boxes[0][1]) # space by gecko
        self.assertGreater(boxes[53][1],boxes[0][1]) # function row by observer
        self.assertGreater(boxes[53][0],boxes[117][0]) # Esc on pet-left
        self.assertEqual(len(boxes),len(set(boxes.values())))

    def test_board_mouse_prop_excluded_from_clickable_alpha(self):
        for skin in ('leopard','crested','fat_tail','gargoyle','giant'):
            p=Pose(Point(0,0),'keyboard',phase=.055,tap=2)
            im=compose_pose(skin,p,1,keyboard_codes={0,36},mouse_buttons=('LMB',))
            body=compose_pose(skin,p,1,include_keyboard=False,keyboard_codes={0,36},mouse_buttons=('LMB',))
            self.assertIsNotNone(im.crop((40,183,375,270)).getchannel('A').getbbox())
            self.assertIsNone(body.crop((40,185,375,270)).getchannel('A').point(lambda a:255 if a>=32 else 0).getbbox())
            self.assertEqual(im.crop((100,30,280,115)).getchannel('A').tobytes(),
                             body.crop((100,30,280,115)).getchannel('A').tobytes())

    def test_fixed_demo_and_availability_reason(self):
        self.assertEqual(demo_sample(.8),(frozenset({0}),()))
        self.assertEqual(demo_sample(2.1),(frozenset({36}),()))
        self.assertEqual(demo_sample(4),(frozenset({0,36,56}),()))
        self.assertEqual(demo_sample(5.2),(frozenset({13,2}),('LMB',)))
        self.assertEqual(demo_sample(DEMO_DURATION),(frozenset(),()))
        self.assertEqual(LocalKeyReader(lambda _:False,lambda:False,lambda:False).availability_detail(),
                         ('blocked','permission-missing'))
        self.assertEqual(LocalKeyReader(lambda _:False,lambda:True,lambda:None).availability_detail(),
                         ('blocked','secure-unknown'))

    def test_no_fake_timer_driven_paw_animation_without_physical_keys(self):
        from dataclasses import replace
        p=Pose(Point(0,0),'keyboard',phase=.055)
        left=compose_pose('leopard',replace(p,tap=0),1.4)
        right=compose_pose('leopard',replace(p,tap=1),1.4)
        both=compose_pose('leopard',replace(p,tap=2),1.4)
        self.assertEqual(left.tobytes(),right.tobytes())
        self.assertEqual(both.tobytes(),left.tobytes())
        active=compose_pose('leopard',p,1.4,keyboard_codes={36})
        held=compose_pose('leopard',replace(p,tap=0,phase=.24),1.4,keyboard_codes={36})
        self.assertEqual(active.tobytes(),held.tobytes())
        self.assertNotEqual(active.tobytes(),left.tobytes())

    def test_current_mouse_delta_bounded_and_clears(self):
        m=MouseMotion()
        m.observe(100,100,1)
        self.assertIsNone(m.target(1))
        m.observe(150,50,1.02)
        self.assertEqual(m.target(1.02),(MOUSE_ANCHOR[0]+9,MOUSE_ANCHOR[1]-6))
        m.observe(100,100,1.04)
        self.assertLess(m.target(1.04)[0],MOUSE_ANCHOR[0])
        self.assertGreater(m.target(1.04)[1],MOUSE_ANCHOR[1])
        for i in range(1,40):m.observe(100,100,1.04+i*.035)
        self.assertIsNone(m.target(2.5))
        self.assertEqual(m.target(2.5,('LMB',)),MOUSE_ANCHOR)
        m.observe(180,100,2.6,False)
        self.assertIsNone(m.target(2.6))

    def test_paw_motion_eases_to_real_target_and_rest(self):
        m=PawMotion();rest=((145,169),(207,170))
        p=m.seek('leopard',((100,200),None),rest,1.)
        self.assertLess(p[0][0],145)
        self.assertGreater(p[0][0],100)
        self.assertEqual(p[1],rest[1])
        for i in range(1,20):p=m.seek('leopard',((100,200),None),rest,1+i*.02)
        self.assertEqual(p[0],(100,200))
        for i in range(20,40):p=m.seek('leopard',(None,None),rest,1+i*.02)
        self.assertEqual(p,rest)
        m.clear();self.assertIsNone(m.points)

    def test_mouse_grasp_mix_eases_and_clears(self):
        m=PawMotion();rest=((145,169),(207,170))
        mixes=[]
        for i in range(12):
            m.seek('leopard',(None,(251,180)),rest,1.+i*.02,mouse=True)
            mixes.append(m.mouse_mix)
        self.assertGreater(mixes[0],0);self.assertLess(mixes[0],1)
        self.assertEqual(mixes,sorted(mixes));self.assertEqual(mixes[-1],1)
        for i in range(12,24):
            m.seek('leopard',(None,None),rest,1.+i*.02)
            mixes.append(m.mouse_mix)
        self.assertGreater(mixes[12],0);self.assertLess(mixes[12],1)
        self.assertEqual(mixes[12:],sorted(mixes[12:],reverse=True))
        self.assertEqual(mixes[-1],0)
        m.seek('leopard',(None,(251,180)),rest,2.,mouse=True)
        m.clear();self.assertEqual(m.mouse_mix,0)


if __name__=='__main__':unittest.main()
