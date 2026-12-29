"""Native AppKit desktop layer. No capture, network or AI services."""
from __future__ import annotations
import io
from collections import OrderedDict
import os
import sys
import time
import logging
from math import sin
from pathlib import Path
from Quartz import (
    CGWindowListCopyWindowInfo,kCGWindowListOptionOnScreenOnly,
    kCGWindowListExcludeDesktopElements,kCGNullWindowID,
    CGEventSourceSecondsSinceLastEventType,
    kCGEventKeyDown,CGEventSourceCounterForEventType,kCGEventSourceStateHIDSystemState,
    kCGEventLeftMouseDown,kCGEventRightMouseDown,kCGEventOtherMouseDown,kCGEventScrollWheel,
)
import AppKit as A
import objc
from PIL import Image
from Foundation import NSObject, NSTimer, NSData, NSUserDefaults
from .engine import Gecko,Rect,Point,Mode,covers_display,select_main_window
from .sprites import compose_pose,animation_key,SKINS,window_occlusion,fit_outside_window,alpha_hits_window,blend_rgba,visual_family
from .input import SpriteHitRegion,PointerCapture,pointer_gate,retain_drag_display,keep_sprite_visible,wants_window_occlusion,IdleActivity,RecentClick
from .drag_anim import LiftGesture
from .key_feedback import (PhysicalFeedback,LocalKeyReader,mac_key_reader,mouse_labels,MODIFIERS,MouseMotion,PawMotion,MOUSE_ANCHOR,
                           demo_sample, DEMO_DURATION)

PANEL=224
LOG=logging.getLogger('MochiGecko')

def ns_screen_rect(screen,primary_top):
    f=screen.visibleFrame()
    return Rect(f.origin.x,primary_top-(f.origin.y+f.size.height),f.size.width,f.size.height)

def screens():
    all_screens=A.NSScreen.screens()
    if not all_screens: raise RuntimeError('No active display')
    f=all_screens[0].frame()
    primary_top=f.origin.y+f.size.height
    return [ns_screen_rect(s,primary_top) for s in all_screens],primary_top

def cursor(primary_top):
    p=A.NSEvent.mouseLocation()
    return Point(p.x,primary_top-p.y)

def physical_displays(primary_top):
    out=[]
    for screen in A.NSScreen.screens():
        f=screen.frame()
        out.append(Rect(f.origin.x,primary_top-(f.origin.y+f.size.height),f.size.width,f.size.height))
    return out

def current_front_window(displays):
    """Read only bounds/owner IDs; no window names, contents, screenshots or AX actions."""
    active=A.NSWorkspace.sharedWorkspace().frontmostApplication()
    if not active:return None,False
    pid=int(active.processIdentifier())
    if pid==os.getpid():return None,False
    entries=CGWindowListCopyWindowInfo(
        kCGWindowListOptionOnScreenOnly|kCGWindowListExcludeDesktopElements,kCGNullWindowID) or []
    normal=[]
    for v in entries:
        if int(v.get('kCGWindowOwnerPID',-1))!=pid or float(v.get('kCGWindowAlpha',1.))<.25:continue
        b=v.get('kCGWindowBounds',{})
        try:r=Rect(float(b['X']),float(b['Y']),float(b['Width']),float(b['Height']))
        except (KeyError,TypeError,ValueError):continue
        if r.w<140 or r.h<100:continue
        # Fullscreen video can be a separate higher-layer window. Its actual
        # display coverage is sufficient; no titles, screenshots or AX access.
        if covers_display(r,displays):return r,True
        if int(v.get('kCGWindowLayer',-1))==0:normal.append(r)
    return select_main_window(normal,displays),False

class PetPanel(A.NSPanel):
    def canBecomeKeyWindow(self): return False
    def canBecomeMainWindow(self): return False

class PetView(A.NSImageView):
    def acceptsFirstMouse_(self,event):return True
    def mouseDown_(self,event):
        self.controller.beginDrag(event)
    def mouseDragged_(self,event):
        self.controller.drag(event)
    def mouseUp_(self,event):
        self.controller.endDrag(event)
    def rightMouseDown_(self,event):
        self.controller.popupMenu(self,event)

class Controller(NSObject):
    def applicationDidFinishLaunching_(self,notification):
        self.active_screens,self.primary_top=screens()
        self.defaults=NSUserDefaults.standardUserDefaults()
        self.skin=self.defaults.stringForKey_('MochiSkin') or 'leopard'
        if self.skin not in SKINS:self.skin='leopard'
        delay=self.defaults.doubleForKey_('MochiDelay') or 20
        self.engine=Gecko(self.active_screens[0],delay=max(5,min(120,delay)))
        self.mode=self.defaults.stringForKey_('MochiMode') or 'auto'
        if self.mode not in [m.value for m in Mode]:self.mode='auto'
        self.engine.set_mode(self.mode)
        self.hidden=False;self.pointer=PointerCapture();self.lift_gesture=LiftGesture();self.recent_click=RecentClick();self.cached_window=None;self.fullscreen_window=False;self.fullscreen_hidden=False;self.last_scan=-10
        self.last_tick=time.monotonic();self.start_time=self.last_tick
        self.last_mouse=cursor(self.primary_top)
        self.activity=IdleActivity(self.last_tick,self.last_mouse)
        self.activity.observe_counts(self.read_pointer_counts(),self.last_tick)
        self.next_activity_scan=self.last_tick+.10
        self.image_cache=OrderedDict(); self.current_key=None; self.current_sprite=None;self.render_offset=Point(0,0);self.render_point=None
        self.hit_region=SpriteHitRegion(None,PANEL);self.display_region=self.hit_region;self.panel_accepting=False
        self.habitat_panel=None;self.habitat_view=None;self.habitat_key=None;self.native_origin=None
        self.menu_tracking=False;self.animation_faulted=False;self.manual_screen=None;self.manual_front_window=None
        self.transition_from=None;self.transition_started=0.;self.last_visual_state=None
        self.key_counter=self.read_key_count();self.last_key_age=None
        enabled=self.defaults.objectForKey_('MochiShowKeycaps')
        self.show_keycaps=True if enabled is None else bool(enabled)
        self.key_feedback=PhysicalFeedback()
        self.mouse_motion=MouseMotion()
        self.mouse_probe_until=None;self.mouse_probe_result='尚未自检'
        self.mouse_probe_seen=(False,False,False);self.mouse_probe_previous=None
        self.mouse_feedback_status='尚未采样'
        self.paw_motion=PawMotion()
        self.visible_keycaps=()
        self.keyboard_demo_start=None;self.keyboard_demo_pulse=-1.
        self.keyboard_probe_until=None;self.keyboard_probe_seen=(False,False)
        self.keyboard_probe_result='尚未自检'
        try:self.key_reader=mac_key_reader()
        except Exception:self.key_reader=LocalKeyReader()
        hx=self.defaults.objectForKey_('MochiHomeX');hy=self.defaults.objectForKey_('MochiHomeY')
        if hx is not None and hy is not None:
            home=Point(float(hx),float(hy))
            for screen in self.active_screens:
                if screen.contains(home):
                    self.engine.set_screen(screen);self.engine.set_home(home);self.engine.pose=self.engine.pose.__class__(home,'idle');break
        self.panel=PetPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            ((0,0),(PANEL,PANEL)),A.NSWindowStyleMaskBorderless|A.NSWindowStyleMaskNonactivatingPanel,A.NSBackingStoreBuffered,False)
        self.panel.setOpaque_(False);self.panel.setBackgroundColor_(A.NSColor.clearColor())
        self.panel.setHasShadow_(False);self.panel.setFloatingPanel_(True);self.panel.setLevel_(A.NSFloatingWindowLevel)
        self.panel.setReleasedWhenClosed_(False);self.panel.setHidesOnDeactivate_(False)
        self.panel.setCollectionBehavior_(A.NSWindowCollectionBehaviorCanJoinAllSpaces | A.NSWindowCollectionBehaviorStationary | A.NSWindowCollectionBehaviorIgnoresCycle | A.NSWindowCollectionBehaviorFullScreenAuxiliary)
        self.panel.setIgnoresMouseEvents_(True)
        self.view=PetView.alloc().initWithFrame_(((0,0),(PANEL,PANEL)))
        self.view.controller=self
        self.view.setImageScaling_(A.NSImageScaleAxesIndependently)
        self.panel.setContentView_(self.view)
        self.status=A.NSStatusBar.systemStatusBar().statusItemWithLength_(A.NSVariableStatusItemLength)
        self.status.button().setTitle_('🦎 Mochi')
        self.raw_image_supported=True
        self.menu=A.NSMenu.alloc().initWithTitle_('Mochi')
        self.menu.setDelegate_(self)
        self.rebuildMenu()
        self.status.setMenu_(self.menu)
        self.render(self.engine.pose,self.last_tick)
        self.panel.orderFrontRegardless()
        self.timer=None
        self.startAnimationTimer()
        # Input gating must not wait for the next animation frame. This cheap
        # timer updates only the current alpha hit-region and local capture.
        # Both timers run in common modes (including native drag tracking).
        self.pointer_timer=self.commonTimer(1/90,'pointerTick:')
        self.update_hit_test(cursor(self.primary_top))
        self.maybeKeyboardOnboarding()
    @objc.python_method
    def commonTimer(self,interval,selector):
        from Foundation import NSRunLoop, NSRunLoopCommonModes
        timer=NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_(interval,self,selector,None,True)
        NSRunLoop.currentRunLoop().addTimer_forMode_(timer,NSRunLoopCommonModes)
        return timer
    @objc.python_method
    def startAnimationTimer(self):
        if self.animation_faulted:
            self.animation_faulted=False;self.current_key=None
        if self.timer is None or not self.timer.isValid():
            self.last_tick=time.monotonic()
            self.animation_faulted=False
            self.current_key=None
            self.timer=self.commonTimer(1/45,'tick:')
    @objc.python_method
    def item(self,label,action,tag=0,checked=False):
        i=A.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(label,action,'')
        i.setTarget_(self);i.setTag_(tag)
        if checked:i.setState_(A.NSControlStateValueOn)
        self.menu.addItem_(i)
        return i
    @objc.python_method
    def rebuildMenu(self):
        self.menu.removeAllItems()
        self.item('Mochi 守宫桌宠 v0.21.6','about:')
        self.menu.addItem_(A.NSMenuItem.separatorItem())
        modes=[('自动 · 闲置后探索','auto'),('自由探索窗口','roam'),('专注 · 留在休息点','focus'),('跟随鼠标','follow'),('暂停动作 · 可拖动','pause')]
        for i,(title,m) in enumerate(modes):self.item(title,'changeMode:',i,self.engine.mode.value==m)
        self.item('立即探索全桌面（30 秒预览）','previewDesktop:')
        self.item('休息栖息地（预览）','previewHabitat:')
        self.keycap_menu_item=self.item(self.keycap_menu_title(),'toggleKeycaps:',checked=getattr(self,'show_keycaps',True))
        self.item('键盘效果演示（固定示例，不读取按键）','previewKeyboard:')
        self.item('键盘授权状态／当前应用路径','keyboardPermission:')
        self.item('向系统申请本应用输入监控（可选）','requestKeyboardAccess:')
        self.keyboard_probe_item=self.item(self.keyboard_probe_title(),'probeKeyboard:')
        self.mouse_probe_item=self.item(self.mouse_probe_title(),'probeMouse:')
        self.menu.addItem_(A.NSMenuItem.separatorItem())
        for i,(skin,v) in enumerate(SKINS.items()):self.item(v[0],'changeSkin:',i,self.skin==skin)
        self.menu.addItem_(A.NSMenuItem.separatorItem())
        for i,seconds in enumerate([10,20,30]):
            self.item(f'闲置 {seconds} 秒后探索','changeDelay:',i,self.engine.delay==seconds)
        self.menu.addItem_(A.NSMenuItem.separatorItem())
        self.item('喂蟋蟀 🦗' if self.skin in ('leopard','fat_tail') else '喂果泥 🍑','feedNow:')
        self.item('恢复默认休息点','resetHome:')
        self.item('复制窗口诊断（仅坐标）','copyDiagnostic:')
        self.item('显示桌宠' if self.hidden else '隐藏桌宠','toggleHidden:')
        self.item('退出 Mochi','quit:')
    @objc.typedSelector(b'v@:@')
    def changeMode_(self,sender):
        self.keyboard_demo_start=None
        self.finishDrag(cancel=True)
        self.engine.set_mode(['auto','roam','focus','follow','pause'][sender.tag()])
        self.startAnimationTimer()
        self.defaults.setObject_forKey_(self.engine.mode.value,'MochiMode')
        self.rebuildMenu()
    @objc.typedSelector(b'v@:@')
    def previewDesktop_(self,sender):
        if self.fullscreen_window or self.fullscreen_hidden:return
        self.finishDrag(cancel=True)
        if self.engine.preview_desktop():
            # This explicit engine override leaves the real hardware idle
            # clock untouched and never overrules hiding for fullscreen.
            if self.hidden:self.toggleHidden_(sender)
            self.startAnimationTimer()
            self.rebuildMenu()
    @objc.typedSelector(b'v@:@')
    def previewHabitat_(self,sender):
        if self.fullscreen_window or self.fullscreen_hidden:return
        self.finishDrag(cancel=True)
        if self.hidden:self.toggleHidden_(sender)
        self.engine.habitat_now()
        self.startAnimationTimer()
        self.rebuildMenu()
    @objc.typedSelector(b'v@:@')
    def changeSkin_(self,sender):
        self.finishDrag(cancel=True)
        self.skin=list(SKINS)[sender.tag()]
        self.defaults.setObject_forKey_(self.skin,'MochiSkin')
        self.current_key=None;self.transition_from=None;self.last_visual_state=None
        self.rebuildMenu()
        self.startAnimationTimer()
        try:self.render(self.engine.pose,time.monotonic())
        except Exception:self.animationError()
    @objc.typedSelector(b'v@:@')
    def changeDelay_(self,sender):
        self.engine.delay=[10,20,30][sender.tag()]
        self.defaults.setDouble_forKey_(self.engine.delay,'MochiDelay')
        self.rebuildMenu()
    @objc.typedSelector(b'v@:@')
    def feedNow_(self,sender):
        self.finishDrag(cancel=True)
        self.engine.feed_now()
    @objc.python_method
    def keycap_menu_title(self):
        if not getattr(self,'show_keycaps',False):
            return '实时键帽／鼠标按键 · 已关闭'
        reader=getattr(self,'key_reader',None)
        status,reason=reader.availability_detail() if reader is not None else ('blocked','api-unavailable')
        suffix={'available':'已授权（可自检）','secure-active':'安全输入暂停',
                'secure-unknown':'安全状态不可确认','permission-missing':'输入监控未授权',
                'api-unavailable':'系统接口不可用','disabled':'已关闭'}[reason]
        return '实时键帽／鼠标按键 · '+suffix
    @objc.python_method
    def keyboard_probe_title(self):
        return '键盘自检（5 秒内长按 A 键） · '+getattr(self,'keyboard_probe_result','尚未自检')
    @objc.python_method
    def keyboard_bundle_identity(self):
        # Local information only. No clipboard, logging or automatic share.
        try:
            from Foundation import NSBundle
            bundle=NSBundle.mainBundle()
            identifier=str(bundle.bundleIdentifier() or '')
            path=str(bundle.bundlePath() or '')
            version=str(bundle.objectForInfoDictionaryKey_('CFBundleShortVersionString') or '未标注')
            expected=Path(path)/'Contents'/'MacOS'/'MochiGecko'
            app_only=(bool(getattr(sys,'frozen',False)) and identifier=='com.mochigecko.desktop'
                      and path.endswith('.app') and Path(sys.executable).resolve()==expected.resolve())
            return path,identifier,version,app_only
        except Exception:return '', '', '未标注',False
    @objc.python_method
    def maybeKeyboardOnboarding(self):
        """Offer consent once for a real, packaged Mochi launch.

        Never call macOS permission APIs automatically: the explanatory
        sheet is our own UI, and only the affirmative button proceeds.
        """
        name='MochiInputOnboardingShown'
        if self.defaults.boolForKey_(name):return False
        _,_,_,app_only=self.keyboard_bundle_identity()
        if not app_only or not self.show_keycaps:return False
        reader=getattr(self,'key_reader',None)
        _,reason=reader.availability_detail() if reader is not None else ('blocked','api-unavailable')
        if reason=='available':
            self.defaults.setBool_forKey_(True,name)
            return False
        if reason!='permission-missing':return False
        # Save the decision-to-show before displaying. Closing or declining
        # the sheet cannot lead to popups at every subsequent launch.
        self.defaults.setBool_forKey_(True,name)
        previous=self.menu_tracking
        self.menu_tracking=True
        self.clear_key_feedback()
        self.setPanelAccepting(False)
        try:
            alert=A.NSAlert.alloc().init()
            alert.setMessageText_('欢迎使用 Mochi 守宫 🦎')
            alert.setInformativeText_('如果你希望 Mochi 跟随真实按键、亮起对应键帽，macOS 需要你为 Mochi 授予“输入监控”权限。它只在本机短暂读取当前物理键位，不记录文字或按键历史，也不联网传输。你可以暂时不用，或从菜单随时关闭这一功能；未授权也可以正常养守宫。')
            alert.addButtonWithTitle_('授予输入监控')
            alert.addButtonWithTitle_('暂时不用')
            A.NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
            if alert.runModal()==A.NSAlertFirstButtonReturn:
                self.requestKeyboardAccess_(None)
        except Exception:
            # Onboarding is optional. A failed alert must not strand the
            # animal or prevent normal desktop use.
            LOG.warning('Input permission onboarding unavailable')
        finally:
            self.menu_tracking=previous
            self.last_tick=time.monotonic()
            self.update_hit_test(cursor(self.primary_top))
        return True
    @objc.typedSelector(b'v@:@')
    def keyboardPermission_(self,sender):
        path,identifier,version,app_only=self.keyboard_bundle_identity()
        reader=getattr(self,'key_reader',None)
        status,reason=reader.availability_detail() if reader is not None else ('blocked','api-unavailable')
        alert=A.NSAlert.alloc().init()
        alert.setMessageText_('键盘输入监控 · 本地诊断')
        alert.setInformativeText_(f'当前应用：{path or "未识别"}\nBundle ID：{identifier or "未识别"}\nBundle 版本：{version}\n执行文件：{sys.executable}\n系统权限检查：{reason}\n'
            +('请检查系统设置中的这一份应用本身，而非旧构建；重新构建后可能需要重新授权，再从 Finder 启动。' if app_only else '当前进程不是打包的 MochiGecko.app。请从 Finder 启动已打包应用，仅授权该应用；这里不会申请整个 Terminal/Python 的输入权限。'))
        alert.runModal()
    @objc.typedSelector(b'v@:@')
    def requestKeyboardAccess_(self,sender):
        # Only direct menu selection or the affirmative onboarding button
        # invokes this. The specifically bundled app alone may present
        # macOS's own consent prompt.
        path,_,_,app_only=self.keyboard_bundle_identity()
        reader=getattr(self,'key_reader',None)
        if app_only:
            # Local signature verification, not a signature modification or
            # Gatekeeper/TCC reset. Only this explicit action invokes it.
            import subprocess
            try:
                signed=subprocess.run(['/usr/bin/codesign','--verify','--strict',path],
                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=6).returncode==0
            except (OSError,subprocess.TimeoutExpired):signed=False
        else:signed=False
        result=('signature-invalid' if app_only and not signed else
                reader.request_access(app_only) if reader is not None else 'api-unavailable')
        messages={'app-required':'请从 Finder 启动已打包的 MochiGecko.app，不会为 Terminal/Python 整体申请权限。',
                  'security-blocked':'安全输入状态未确认或正在启用，暂不申请。',
                  'signature-invalid':'当前应用签名未通过本地核验；不会申请输入权限。请重新构建应用。',
                  'api-unavailable':'当前系统接口不可用。',
                  'already-granted':'系统已确认本应用权限。',
                  'granted':'系统已确认授权；建议退出重开应用后自检。',
                  'not-granted':'系统尚未确认授权。请在系统设置的输入监控中检查这份应用，退出并从 Finder 重新打开。'}
        alert=A.NSAlert.alloc().init();alert.setMessageText_('输入监控授权')
        alert.setInformativeText_(messages[result])
        if result=='not-granted':
            alert.addButtonWithTitle_('打开系统设置')
            alert.addButtonWithTitle_('稍后处理')
            if alert.runModal()==A.NSAlertFirstButtonReturn:
                self.openKeyboardSettings()
        else:alert.runModal()
        self.rebuildMenu()
    @objc.python_method
    def openKeyboardSettings(self):
        # Open the privacy pane only on an explicit click. No setting is
        # changed here; on releases where the deep link differs, use the
        # manual System Settings path instead.
        try:
            from Foundation import NSURL
            url=NSURL.URLWithString_('x-apple.systempreferences:com.apple.preference.security?Privacy_ListenEvent')
            return bool(A.NSWorkspace.sharedWorkspace().openURL_(url))
        except Exception:return False
    @objc.typedSelector(b'v@:@')
    def probeKeyboard_(self,sender):
        # Explicit fixed-code experiment; never read other keys in this
        # five-second diagnostic window, never record typed strings.
        self.keyboard_demo_start=None
        self.clear_key_feedback()
        self.keyboard_probe_until=time.monotonic()+5.
        self.keyboard_probe_seen=(False,False);self.keyboard_probe_result='自检中，请长按 A'
        self.rebuildMenu()
    @objc.python_method
    def sample_keyboard_probe(self,now):
        until=getattr(self,'keyboard_probe_until',None)
        if until is None:return False
        reader=getattr(self,'key_reader',None)
        if self.hidden or self.fullscreen_window or self.fullscreen_hidden or not self.show_keycaps:
            self.keyboard_probe_result='已取消';self.keyboard_probe_until=None;return True
        if self.menu_tracking:return True
        reason,hid,session=reader.probe_a() if reader is not None else ('api-unavailable',None,None)
        if reason!='available':
            self.keyboard_probe_result='未检测（'+reason+'）'
            self.keyboard_probe_until=None
        else:
            seen=self.keyboard_probe_seen
            self.keyboard_probe_seen=(seen[0] or hid is True,seen[1] or session is True)
            if now>=until:
                h,s=self.keyboard_probe_seen
                self.keyboard_probe_result='HID '+('✓' if h else '—')+'／会话 '+('✓' if s else '—')
                self.keyboard_probe_until=None
            elif any(self.keyboard_probe_seen):
                self.keyboard_probe_result='已检测 A，请松开'
        item=getattr(self,'keyboard_probe_item',None)
        if item is not None:item.setTitle_(self.keyboard_probe_title())
        return True
    @objc.python_method
    def keyboard_demo_at(self,now):
        start=getattr(self,'keyboard_demo_start',None)
        if start is None:return None
        if now-start>=DEMO_DURATION:
            self.keyboard_demo_start=None;self.keyboard_demo_pulse=-1.
            self.key_counter=self.read_key_count();self.last_key_age=None
            self.clear_visible_keycaps()
            return None
        return demo_sample(max(0.,now-start))
    @objc.typedSelector(b'v@:@')
    def previewKeyboard_(self,sender):
        if self.fullscreen_window or self.fullscreen_hidden:return
        self.finishDrag(cancel=True)
        if self.hidden:self.toggleHidden_(sender)
        self.clear_key_feedback()
        if self.engine.mode==Mode.PAUSE:self.engine.set_mode(Mode.AUTO)
        self.keyboard_demo_start=time.monotonic()
        self.keyboard_demo_pulse=-1.
        self.startAnimationTimer()
        self.rebuildMenu()
    @objc.typedSelector(b'v@:@')
    def toggleKeycaps_(self,sender):
        self.show_keycaps=not self.show_keycaps
        self.keyboard_demo_start=None
        self.defaults.setBool_forKey_(self.show_keycaps,'MochiShowKeycaps')
        self.clear_key_feedback()
        self.rebuildMenu()
    @objc.typedSelector(b'v@:@')
    def toggleHidden_(self,sender):
        self.hidden=not self.hidden
        self.activity.mark(time.monotonic())
        self.activity.observe_counts(self.read_pointer_counts(),time.monotonic())
        self.key_counter=self.read_key_count();self.last_key_age=None
        if self.hidden:
            self.keyboard_demo_start=None
            self.clear_key_feedback()
            self.finishDrag(cancel=True)
            self.setPanelAccepting(False)
            self.panel.orderOut_(None)
            self.renderHabitat(None)
        else:
            self.last_scan=-10
            self.startAnimationTimer()
            if not self.fullscreen_window and not self.fullscreen_hidden:self.panel.orderFrontRegardless()
        self.rebuildMenu()
    @objc.typedSelector(b'v@:@')
    def about_(self,sender):
        alert=A.NSAlert.alloc().init()
        alert.setMessageText_('Mochi Gecko 🦎')
        alert.setInformativeText_('作者 / Author: Nora\n\n原创桌宠。实时键帽在小键盘上高亮当前物理键位（ANSI 美式位置），不会读取文字、记录历史或联网；可在菜单关闭。未授权、接口不可用或安全状态未知时不会模拟随机打字；安全输入启用时暂停键鼠反馈。若你愿意，可手动在系统设置的隐私与安全性／输入监控中授权运行本程序的应用（Terminal／Python 或 Mochi）；程序不会自动申请权限。点击会互动，双击会触发下一次互动；拖动可设置休息点；右击或点击顶部菜单栏 🦎 Mochi 可换皮肤、跟随鼠标、暂停或退出。')
        alert.runModal()
    @objc.typedSelector(b'v@:@')
    def copyDiagnostic_(self,sender):
        g=self.engine;p=g.pose
        raw=physical_displays(self.primary_top)
        details=f"Mochi 0.21.6\nfrontWindow={self.cached_window}\nvisibleDisplays={self.active_screens}\nphysicalDisplays={raw}\nscreen={g.screen}\npet={p.point} rendered={self.render_point} phase={g.approach_phase} state={p.state} angle={p.angle:.1f}\nattached={g.attached} route={g.path} fullscreen={self.fullscreen_window} free_roam={p.free_roam} ledge={p.ledge} screen_edge={g.screen_edge}\nclickable={self.panel_accepting} pointer_capture={self.pointer.active} animation_fault={self.animation_faulted} idle_seconds={self.activity.seconds(time.monotonic()):.1f}"
        pb=A.NSPasteboard.generalPasteboard();pb.clearContents()
        pb.setString_forType_(details,A.NSPasteboardTypeString)
    @objc.typedSelector(b'v@:@')
    def quit_(self,sender):
        self.clear_key_feedback()
        self.finishDrag(cancel=True)
        self.setPanelAccepting(False)
        if self.timer is not None:self.timer.invalidate()
        self.renderHabitat(None)
        self.pointer_timer.invalidate()
        A.NSApplication.sharedApplication().terminate_(None)
    @objc.typedSelector(b'v@:@')
    def resetHome_(self,sender):
        self.finishDrag(cancel=True)
        self.manual_screen=None;self.manual_front_window=None
        self.engine.reset_home()
        self.defaults.removeObjectForKey_('MochiHomeX')
        self.defaults.removeObjectForKey_('MochiHomeY')
        self.engine.rest_at_drag=False
        self.engine.set_mode(self.engine.mode)
    @objc.python_method
    def read_key_count(self):
        try:return int(CGEventSourceCounterForEventType(kCGEventSourceStateHIDSystemState,kCGEventKeyDown))
        except Exception:return None
    @objc.python_method
    def clear_key_feedback(self,status='blocked'):
        # Current labelled image is never cached. Restore the generic current
        # sprite immediately on privacy/visibility changes, including pauses.
        feedback=getattr(self,'key_feedback',None)
        if feedback is not None:feedback.clear(status)
        if getattr(self,'mouse_motion',None) is not None:self.mouse_motion.clear()
        if getattr(self,'paw_motion',None) is not None:self.paw_motion.clear()
        if getattr(self,'visible_keycaps',()):
            self.visible_keycaps=()
            self.current_key=None
            if self.current_sprite is not None:
                self.view.setImage_(self.make_nsimage(self.current_sprite))
    @objc.python_method
    def mouse_feedback_reason(self,p):
        e=self.engine
        if not getattr(self,'show_keycaps',False):return '键鼠反馈已关闭'
        if self.hidden or self.menu_tracking:return '宠物隐藏／菜单打开'
        if self.fullscreen_window or self.fullscreen_hidden or e.fullscreen:return '全屏保护'
        if self.pointer.active or e.dragged or self.hit_test(p,padding=2.5):return '宠物本体互动／拖动'
        if self.animation_faulted:return '动画暂时暂停'
        if e.mode==Mode.PAUSE:return '暂停模式'
        # If the user is already typing in Follow/Roam, real mouse actions
        # still belong to that displayed keyboard/mouse prop.
        if e.pose.state=='keyboard' and e.portal_elapsed is None:return '可显示'
        if e.mode in (Mode.FOLLOW,Mode.ROAM):return '跟随／自由探索模式保留鼠标控制'
        if e.portal_elapsed is not None:return '正在回休息点'
        if e.attached or e.free_roam or e.path is not None or e.tree_stage is not None:return '正在探索'
        if e.manual_feed or e.clock<e.petted_until or e.angry_since is not None or e.hunt_start is not None:return '正在互动'
        if e.pose.point.distance(e.home())>16:return '未到休息点'
        if e.pose.state not in ('idle','keyboard','settle','sleep','track','sniff','walk','run',*e.IDLE_ACTIONS):
            return '当前动作 '+str(e.pose.state)
        return '可显示'

    @objc.python_method
    def mouse_feedback_eligible(self,p):
        return self.mouse_feedback_reason(p)=='可显示'

    @objc.python_method
    def mouse_snapshot(self):
        """Read only current pointer and real button/counter states."""
        p=cursor(self.primary_top)
        try:mask=int(A.NSEvent.pressedMouseButtons())
        except Exception:mask=0
        try:
            import Quartz as Q
            state=Q.kCGEventSourceStateHIDSystemState
            for code in range(3):
                if Q.CGEventSourceButtonState(state,code):mask|=1<<code
        except Exception:pass
        return p,mask,self.read_pointer_counts()

    @objc.python_method
    def mouse_probe_title(self):
        return '鼠标自检（5 秒内移动、左右击） · '+getattr(self,'mouse_probe_result','尚未自检')

    @objc.typedSelector(b'v@:@')
    def probeMouse_(self,sender):
        self.keyboard_demo_start=None;self.keyboard_probe_until=None
        self.clear_key_feedback()
        self.mouse_probe_until=time.monotonic()+5.
        self.mouse_probe_seen=(False,False,False);self.mouse_probe_previous=None
        self.mouse_probe_result='请移动鼠标并在宠物外左右击'
        self.rebuildMenu()

    @objc.python_method
    def sample_mouse_probe(self,now):
        until=getattr(self,'mouse_probe_until',None)
        if until is None:return
        if self.menu_tracking:return
        reader=getattr(self,'key_reader',None)
        if reader is None or reader.security_status()!='safe':
            self.mouse_probe_result='安全输入保护／不可确认';self.mouse_probe_until=None
        elif self.hidden or self.fullscreen_window or self.fullscreen_hidden:
            self.mouse_probe_result='已取消';self.mouse_probe_until=None
        else:
            try:
                p,mask,counts=self.mouse_snapshot()
                prior=getattr(self,'mouse_probe_previous',None)
                seen=self.mouse_probe_seen
                moved=prior is not None and p.distance(prior[0])>=.35
                changed=tuple(prior is not None and old is not None and new is not None and new>old
                    for old,new in zip(prior[1][:2] if prior else (None,None),counts[:2]))
                self.mouse_probe_previous=(p,counts)
                self.mouse_probe_seen=(seen[0] or moved,seen[1] or bool(mask&1) or changed[0],seen[2] or bool(mask&2) or changed[1])
                a,b,c=self.mouse_probe_seen
                self.mouse_probe_result='移动 '+('✓' if a else '—')+' 左键 '+('✓' if b else '—')+' 右键 '+('✓' if c else '—')+'／'+self.mouse_feedback_reason(p)
                if now>=until:self.mouse_probe_until=None
            except Exception:
                self.mouse_probe_result='鼠标接口调用失败';self.mouse_probe_until=None
        if self.mouse_probe_until is None:self.mouse_probe_previous=None
        item=getattr(self,'mouse_probe_item',None)
        if item is not None:item.setTitle_(self.mouse_probe_title())

    @objc.python_method
    def sample_key_feedback(self,now):
        feedback=getattr(self,'key_feedback',None)
        if feedback is None:return
        self.sample_mouse_probe(now)
        if self.sample_keyboard_probe(now):
            feedback.clear('blocked')
            return
        if self.keyboard_demo_at(now) is not None:
            feedback.clear('blocked')
            return
        if (self.hidden or self.menu_tracking or self.fullscreen_window or self.fullscreen_hidden
                or self.pointer.active or self.animation_faulted or self.engine.mode==Mode.PAUSE):
            self.clear_key_feedback()
            return
        status,keys=self.key_reader.read(physical=self.show_keycaps)
        previous_status=feedback.status
        feedback.observe(keys,now,status)
        status=feedback.status
        if status=='secure':
            self.clear_key_feedback('secure')
            return
        if status!='live':
            # No fabricated typing or key labels when physical state is unknown.
            if previous_status=='live':
                self.clear_visible_keycaps()
                if getattr(self,'paw_motion',None) is not None:self.paw_motion.clear()
        if not self.show_keycaps or self.key_reader.security_status()!='safe':
            if getattr(self,'mouse_motion',None) is not None:self.mouse_motion.clear()
            return
        # Raw pointer sampling is independent of the pose gate. During a
        # portal or social pose we retain only the current short motion cue,
        # then the first eligible frame can visibly respond immediately.
        # True pet contact clears rather than interpreting a local drag as
        # an external mouse action.
        try:
            p,mask,counts=self.mouse_snapshot()
            reason=self.mouse_feedback_reason(p);self.mouse_feedback_status=reason
            if getattr(self,'mouse_motion',None) is None:self.mouse_motion=MouseMotion()
            external=not self.pointer.active and not self.hit_test(p,padding=2.5)
            self.mouse_motion.observe(p.x,p.y,now,external)
            if external:
                feedback.buttons=self.mouse_motion.observe_buttons(mask,counts,now)
            else:feedback.buttons=()
        except Exception:
            self.mouse_feedback_status='鼠标接口调用失败'
            feedback.buttons=()
            if getattr(self,'mouse_motion',None) is not None:self.mouse_motion.clear()
        # Normal release is rendered on the next frame; security changes clear immediately.
    @objc.python_method
    def clear_visible_keycaps(self):
        if getattr(self,'visible_keycaps',()):
            self.visible_keycaps=()
            self.current_key=None
            if self.current_sprite is not None:self.view.setImage_(self.make_nsimage(self.current_sprite))
    @objc.python_method
    def detect_typing(self,dt,allow_animation=True):
        # Aggregate count tracks idle time only; actual visual identity and
        # arm positions come exclusively from physically observed keys.
        now=time.monotonic()
        if getattr(self,'keyboard_probe_until',None) is not None:return
        demo=self.keyboard_demo_at(now)
        if demo is not None:
            if allow_animation and self.engine.mode!=Mode.PAUSE:
                self.activity.mark(now)
                if self.engine.clock>=self.engine.keyboard_until and self.engine.portal_elapsed is None:
                    self.engine.keypress(1)
                self.engine.key_time=self.engine.clock-.25
                self.engine.keyboard_until=max(self.engine.keyboard_until,self.engine.clock+.25)
            return
        count=self.read_key_count()
        delta=0
        if count is not None and self.key_counter is not None and count>self.key_counter:
            delta=min(count-self.key_counter,50)
        self.key_counter=count
        try:age=float(CGEventSourceSecondsSinceLastEventType(kCGEventSourceStateHIDSystemState,kCGEventKeyDown))
        except Exception:age=None
        if not delta and age is not None and age<.14 and self.last_key_age is not None and age<self.last_key_age-.008:
            delta=1
        self.last_key_age=age
        now=time.monotonic()
        feedback=getattr(self,'key_feedback',None)
        if delta or (feedback is not None and feedback.active-MODIFIERS):
            self.activity.mark(now)
            if getattr(self,"lift_gesture",None) is not None and (self.lift_gesture.dizzy_at is not None or self.lift_gesture.settle_at is not None):
                self.lift_gesture.reset();self.current_key=None
        if not allow_animation or self.engine.mode==Mode.PAUSE:return
        if feedback is None:return
        reader=getattr(self,'key_reader',None)
        security=reader.security_status() if reader is not None else 'blocked'
        if security!='safe':
            self.clear_key_feedback(security)
            return
        codes=feedback.displayed_codes(now)
        if self.show_keycaps and codes:
            pulse,_=feedback.pulse(now,delta)
            if pulse or (self.engine.clock>=self.engine.keyboard_until and self.engine.portal_elapsed is None):
                self.engine.keypress(1)
            # A physical key stays depressed until release, never alternates
            # paws on OS repeat or aggregate input count.
            self.engine.key_time=self.engine.clock-.25
            self.engine.keyboard_until=max(self.engine.keyboard_until,self.engine.clock+.25)
        elif (self.show_keycaps and getattr(self,'mouse_motion',None)
              and (self.mouse_motion.displayed_buttons(now) or self.mouse_motion.target(now))
              and self.mouse_feedback_eligible(cursor(self.primary_top))):
            # No keypress or fake keyboard state is generated. Interrupt a
            # quiet idle pose and show the real mouse via the existing prop.
            self.engine._clear_idle_action()
            self.engine.key_time=self.engine.clock-.25
            self.engine.keyboard_until=max(self.engine.keyboard_until,self.engine.clock+.25)
        # Aggregate counts are useful for idle/wake tracking only. If state
        # isn't available, don't create artificial typing animation.
    @objc.python_method
    def read_pointer_counts(self):
        # Aggregate hardware counters only; never install global event taps.
        counts=[]
        for event_type in (kCGEventLeftMouseDown,kCGEventRightMouseDown,kCGEventOtherMouseDown,kCGEventScrollWheel):
            try:counts.append(int(CGEventSourceCounterForEventType(kCGEventSourceStateHIDSystemState,event_type)))
            except Exception:counts.append(None)
        return tuple(counts)
    @objc.typedSelector(b'v@:@')
    def menuWillOpen_(self,menu):
        self.activity.mark(time.monotonic())
        self.menu_tracking=True
        self.keyboard_demo_start=None
        self.clear_key_feedback()
        if getattr(self,'keycap_menu_item',None) is not None:
            self.keycap_menu_item.setTitle_(self.keycap_menu_title())
        if getattr(self,'keyboard_probe_item',None) is not None:
            self.keyboard_probe_item.setTitle_(self.keyboard_probe_title())
        if getattr(self,'mouse_probe_item',None) is not None:
            self.mouse_probe_item.setTitle_(self.mouse_probe_title())
        self.finishDrag(cancel=True)
        self.setPanelAccepting(False)
    @objc.typedSelector(b'v@:@')
    def menuDidClose_(self,menu):
        self.activity.mark(time.monotonic())
        self.menu_tracking=False
        self.last_tick=time.monotonic();self.last_scan=-10
        self.key_counter=self.read_key_count();self.last_key_age=None
        self.update_hit_test(cursor(self.primary_top))
    @objc.python_method
    def eventPoint(self,event=None):
        # Prefer the already-delivered local mouse event's global Quartz
        # location. Converting window-relative coordinates using the
        # panel's *new* origin can double movement when animation or a
        # prior drag event moved the panel while this event was queued.
        if event is not None:
            try:
                from Quartz import CGEventGetLocation
                qevent=event.CGEvent()
                if qevent is not None:
                    p=CGEventGetLocation(qevent)
                    return Point(float(p.x),float(p.y))
            except Exception:pass
            try:
                p=self.panel.convertPointToScreen_(event.locationInWindow())
                return Point(float(p.x),self.primary_top-float(p.y))
            except Exception:pass
        return cursor(self.primary_top)
    @objc.python_method
    def setPanelAccepting(self,accepting):
        accepting=bool(accepting)
        if self.panel_accepting!=accepting:
            self.panel.setIgnoresMouseEvents_(not accepting)
            self.panel_accepting=accepting
    @objc.python_method
    def popupMenu(self,view,event):
        if self.hidden or self.fullscreen_window or self.fullscreen_hidden:return
        if not self.hit_test(self.eventPoint(event),padding=4.5):return
        self.finishDrag(cancel=True)
        # The status-bar menu is independently accessible even if the pet is
        # moving, invisible, or the animation renderer has failed.
        self.menu_tracking=True;self.clear_key_feedback();self.setPanelAccepting(False)
        try:A.NSMenu.popUpContextMenu_withEvent_forView_(self.menu,event,view)
        finally:
            self.menu_tracking=False;self.update_hit_test(cursor(self.primary_top))
    @objc.python_method
    def beginDrag(self,event=None):
        if self.hidden or self.menu_tracking or self.fullscreen_window or self.fullscreen_hidden:return
        p=self.eventPoint(event)
        if not self.hit_test(p,padding=4.5) and not self.recent_click.allows(
                p,time.monotonic(),self.render_point,PANEL):return
        # Capture the actual rendered centre. The logical engine anchor can be
        # shifted by collision/occlusion; using it caused the pet to jump away.
        center=self.render_point or self.engine.pose.point
        if self.pointer.begin(p,center,time.monotonic()):
            self.lift_gesture=LiftGesture()
            self.last_drag_render_at=-10.
            self.current_key=None
            self.keyboard_demo_start=None
            self.clear_key_feedback()
            self.activity.mark(time.monotonic())
            self.setPanelAccepting(True)
    @objc.python_method
    def drag(self,event=None):
        if not self.pointer.active:return
        grabbed=self.eventPoint(event)
        first_movement=not self.pointer.moved
        point=self.pointer.move(grabbed)
        if point is None:return
        try:
            now=time.monotonic()
            if first_movement:
                # The actual drag threshold, not a click or a stationary
                # press, starts suspension. Use the preceding local grab
                # coordinate to retain the first genuine direction cue.
                elapsed=max(.012,min(.10,now-self.pointer.started))
                self.lift_gesture.engage(self.pointer.origin,now-elapsed)
            self.lift_gesture.move(grabbed,now)
            screen=next((s for s in self.active_screens if s.contains(point)),self.engine.screen)
            # The centre can trail the mouse across a display boundary, so
            # use the intended centre when choosing a new display.
            self.engine.set_screen(screen)
            self.manual_screen=screen;self.manual_front_window=self.cached_window
            pose=self.engine.drag(point)
            if self.animation_faulted:
                self.render_offset=Point(0,0)
                self.positionPanel(pose.point)
            elif first_movement or now-getattr(self,'last_drag_render_at',-10.)>=1/45:
                self.render_offset=Point(0,0)
                self.render(pose,time.monotonic())
                self.last_drag_render_at=now
            else:
                # Move the panel at full native input cadence. The drawing
                # follows its last grip offset until the next animation
                # frame; fast mouse events never queue expensive art renders.
                off=self.render_offset
                self.positionPanel(Point(pose.point.x+off.x,pose.point.y+off.y))
        except Exception:
            self.animationError(preserve_capture=True)
            if self.engine.dragged:self.positionPanel(self.engine.pose.point)
    @objc.python_method
    def finishDrag(self,cancel=False):
        origin=self.pointer.origin
        kind=self.pointer.finish()
        gesture=getattr(self,'lift_gesture',None)
        if gesture is not None:
            had_dizzy=gesture.dizzy_at is not None or gesture.settle_at is not None
            if kind=='drag':gesture.release(time.monotonic(),cancel=cancel or self.engine.mode==Mode.PAUSE,offset=self.render_offset)
            elif cancel or kind=='click':gesture.reset()
            if kind is not None or (cancel and had_dizzy):self.current_key=None
        if cancel or kind=='drag':self.recent_click.clear()
        if kind is None:
            if cancel and self.engine.dragged:self.engine.release(set_home=False)
            return
        self.activity.mark(time.monotonic())
        self.key_counter=self.read_key_count();self.last_key_age=None
        if kind=='drag' and self.engine.dragged:
            # Commit the last definitely displayed position even if mouse-up
            # was swallowed by a native menu, Space change or missed delivery.
            self.engine.release(set_home=True)
            home=self.engine.home()
            self.defaults.setDouble_forKey_(home.x,'MochiHomeX');self.defaults.setDouble_forKey_(home.y,'MochiHomeY')
            self.manual_screen=self.engine.screen;self.manual_front_window=self.cached_window
            self.current_key=None
            if not (self.hidden or self.fullscreen_window or self.fullscreen_hidden or self.animation_faulted):
                try:self.render(self.engine.pose,time.monotonic())
                except Exception:self.animationError()
        elif self.engine.dragged:self.engine.release(set_home=False)
        elif not cancel:
            self.recent_click.record(origin,time.monotonic())
            self.engine.pet()
        self.update_hit_test(cursor(self.primary_top))
    @objc.python_method
    def endDrag(self,event=None):
        if not self.pointer.active:return
        # AppKit may coalesce the last drag event. Apply an actual mouse-up
        # location exactly once; a missing mouse-up never invents movement.
        if event is not None:self.drag(event)
        self.finishDrag(cancel=False)
    @objc.python_method
    def animationError(self,preserve_capture=False):
        if not self.animation_faulted:LOG.exception('Desktop animation tick failed')
        # The cheap pointer timer stays alive: an animation failure should
        # not leave a visible, untouchable pet until the app is restarted.
        self.animation_faulted=True
        self.keyboard_demo_start=None
        self.clear_key_feedback()
        self.renderHabitat(None)
        if not preserve_capture:self.finishDrag(cancel=True)
        self.engine.set_mode(Mode.PAUSE)
        self.transition_from=None
        self.rebuildMenu()
        # Keep the lightweight scan path alive so fullscreen remains safe and
        # the pet can be repositioned even if its animation pipeline failed.
        self.last_scan=time.monotonic()
        if self.hit_region.bounds is None:self.setPanelAccepting(False)
    @objc.typedSelector(b'v@:@')
    def pointerTick_(self,timer):
        try:
            now=time.monotonic()
            if self.pointer.active:
                if self.hidden or self.fullscreen_window or self.fullscreen_hidden or self.menu_tracking:
                    self.finishDrag(cancel=True)
                else:
                    try:pressed=bool(int(A.NSEvent.pressedMouseButtons())&1)
                    except Exception:pressed=True
                    if self.pointer.missing_release(pressed,now):self.finishDrag(cancel=False)
            self.update_hit_test(cursor(self.primary_top))
            self.sample_key_feedback(now)
        except Exception:
            LOG.exception('Pointer gating failed')
            # Fail open to other applications. Do not keep a global capture.
            try:self.finishDrag(cancel=True)
            except Exception:pass
            self.setPanelAccepting(False)
    @objc.python_method
    def idle_seconds(self,now):
        return self.activity.seconds(now)
    @objc.python_method
    def renderHabitat(self,tree):
        """Anchor the decor to the desktop, not to the moving pet bitmap.
        A fixed click-through window is never rebuilt per animation frame."""
        if tree is None or self.hidden or self.fullscreen_window:
            if self.habitat_key is not None and self.habitat_panel is not None:self.habitat_panel.orderOut_(None)
            self.habitat_key=None
            return
        from .habitat import habitat_placement,habitat_asset
        key=(self.skin,tree.x,tree.y,self.primary_top)
        if self.habitat_key==key:return
        if self.habitat_panel is None:
            panel=PetPanel.alloc().initWithContentRect_styleMask_backing_defer_(
                ((0,0),(1,1)),A.NSWindowStyleMaskBorderless|A.NSWindowStyleMaskNonactivatingPanel,A.NSBackingStoreBuffered,False)
            panel.setOpaque_(False);panel.setBackgroundColor_(A.NSColor.clearColor())
            panel.setHasShadow_(False);panel.setFloatingPanel_(True)
            panel.setLevel_(A.NSFloatingWindowLevel-1)
            panel.setReleasedWhenClosed_(False);panel.setHidesOnDeactivate_(False)
            panel.setCollectionBehavior_(A.NSWindowCollectionBehaviorCanJoinAllSpaces | A.NSWindowCollectionBehaviorStationary | A.NSWindowCollectionBehaviorIgnoresCycle | A.NSWindowCollectionBehaviorFullScreenAuxiliary)
            panel.setIgnoresMouseEvents_(True)
            view=A.NSImageView.alloc().initWithFrame_(((0,0),(1,1)))
            view.setImageScaling_(A.NSImageScaleAxesIndependently)
            panel.setContentView_(view)
            self.habitat_panel=panel;self.habitat_view=view
        x,y,w,h=habitat_placement(self.skin,tree,PANEL)
        self.habitat_view.setImage_(self.make_nsimage(habitat_asset(self.skin)[0]))
        self.habitat_panel.setFrame_display_(((x,self.primary_top-y-h),(w,h)),True)
        self.habitat_view.setFrame_(((0,0),(w,h)))
        self.habitat_panel.orderFrontRegardless()
        self.habitat_key=key
    @objc.python_method
    def renderLift(self,pose,now):
        gesture=getattr(self,'lift_gesture',None)
        if gesture is None:return False
        phase=gesture.dizzy_phase(now)
        settled=gesture.settle_sample(now)
        dizziness=gesture.dizzy_visual(now)
        held=self.pointer.active and self.pointer.moved and self.engine.dragged
        if not held and phase is None and settled is None:return False
        if not held and (pose.state!='idle' or pose.point.distance(self.engine.home())>7 or pose.opacity<.99):
            gesture.reset();self.current_key=None
            return False
        from .held_pet import held_pet,dizzy_pet,held_anchor
        self.renderHabitat(None)
        # During lift the animal hangs from its fixed artwork grip. Blend
        # only the panel offset, not pixels or the rest-point simulation.
        offset=Point(0,0)
        visual={'dizziness':dizziness} if dizziness is not None else {}
        if held:
            lift,sway,tail,wiggle,blink,effort,bounce=gesture.sample(now)
            im=held_pet(self.skin,lift,sway,tail,wiggle,blink,effort,bounce,**visual)
            self.last_drag_render_at=now
            gx,gy=held_anchor(self.skin)
            original=self.pointer.origin;center=self.pointer.center
            offset=Point((original.x-center.x-(gx-192)*PANEL/384)*lift,
                         (original.y-center.y-(gy-192)*PANEL/384)*lift)
        elif settled is not None:
            values,offset=settled
            im=held_pet(self.skin,*values,**visual)
        else:im=dizzy_pet(self.skin,phase,**visual)
        self.current_key=None;self.current_sprite=im;self.visible_keycaps=()
        self.hit_region=SpriteHitRegion(im,PANEL);self.display_region=self.hit_region
        self.render_offset=offset
        self.view.setImage_(self.make_nsimage(im))
        self.positionPanel(Point(pose.point.x+offset.x,pose.point.y+offset.y))
        return True
    @objc.python_method
    def render(self,pose,now):
        if self.renderLift(pose,now):return
        self.renderHabitat(getattr(pose,'tree',None))
        elapsed=now-self.start_time
        state=pose.state
        feedback=getattr(self,'key_feedback',None)
        demo=self.keyboard_demo_at(now)
        codes=feedback.displayed_codes(now) if feedback is not None else frozenset()
        motion=getattr(self,'mouse_motion',None)
        buttons=motion.displayed_buttons(now) if motion is not None else ()
        mouse_target=motion.target(now,buttons) if motion is not None else None
        # Never float text over the head: input appears only on the real
        # keyboard/mouse prop. Short keys during the walk home may be missed.
        if self.hidden or self.menu_tracking or self.fullscreen_window or self.fullscreen_hidden or state!='keyboard':
            codes=();buttons=();demo=None;mouse_target=None
        elif demo is not None:
            codes,buttons=demo
            mouse_target=(MOUSE_ANCHOR[0]+4*sin((now-self.keyboard_demo_start)*7),MOUSE_ANCHOR[1]) if buttons else None
        elif not getattr(self,'show_keycaps',False):
            codes=();buttons=();mouse_target=None
        elif codes or buttons or mouse_target:
            reader=getattr(self,'key_reader',None)
            security=reader.security_status() if reader is not None else 'blocked'
            if security!='safe':
                self.clear_key_feedback(security)
                codes=();buttons=();mouse_target=None
        codes=tuple(sorted(codes))
        is_demo=demo is not None
        targets=None;mouse_mix=0.
        if getattr(self,'paw_motion',None) is None:self.paw_motion=PawMotion()
        if state=='keyboard' and not (self.hidden or self.menu_tracking or self.fullscreen_window or self.fullscreen_hidden):
            from .key_paw import key_targets,rest_targets
            rest=rest_targets(self.skin)
            target=self.paw_motion.seek(self.skin,key_targets(codes,mouse_target,buttons),rest,now,mouse=bool(mouse_target is not None or buttons))
            mouse_mix=round(self.paw_motion.mouse_mix,3)
            # Only the current rendered geometry is retained; while keys
            # release, paws ease to the authored rest pose without invented tap.
            if target!=rest:targets=target
        else:self.paw_motion.clear()
        if self.engine.mode==Mode.PAUSE and self.current_key is not None and not self.pointer.active and not self.engine.fullscreen and self.engine.reappear_time is None:
            # Freeze the displayed frame but permit dragging in pause mode.
            off=self.render_offset
            self.positionPanel(Point(pose.point.x+off.x,pose.point.y+off.y))
            return
        occlusion=self.cached_window if wants_window_occlusion(
            has_window=self.cached_window is not None,dragging=self.pointer.active,
            free_roam=pose.free_roam,state=state,attached=self.engine.attached,
            has_path=self.engine.path is not None,
            exploring=self.engine.mode in (Mode.ROAM,Mode.AUTO),
            distance_home=pose.point.distance(self.engine.home())) else None
        # Side-on window climbers intentionally grip the first 4 points of
        # the ledge; any deeper overlap still triggers whole-body correction.
        if occlusion is not None and pose.ledge=='window':
            occlusion=occlusion.inset(4)
        occ_key=None if occlusion is None else tuple(round(v,1) for v in (occlusion.x-pose.point.x,occlusion.y-pose.point.y,occlusion.w,occlusion.h))
        # Window movement/occlusion is not a texture change. Retain the
        # expensive base image by visual key and only recompute placement.
        if state=='keyboard':
            from dataclasses import replace
            pose=replace(pose,phase=.25,tap=0)
        visual_key=(self.skin,state,animation_key(self.skin,pose,elapsed),pose.tap,
             round(pose.angle),pose.flip,round(pose.opacity*50),round(pose.scale*50),
             round(pose.effect*24),round(pose.lift),pose.ledge,pose.free_roam)
        # Label identity belongs ONLY to the currently visible render key;
        # the OrderedDict below is indexed by generic body pose alone.
        key=(visual_key,occ_key,self.engine.screen,self.engine.attached,self.pointer.active,codes,buttons,is_demo,mouse_target,targets,mouse_mix)
        family=visual_family(pose)
        previous=self.last_visual_state
        # Render the current articulated pose directly. Never dissolve
        # separate character drawings into one another: that changes the coat.
        self.transition_from=None
        self.last_visual_state=family
        blending=self.transition_from is not None and now-self.transition_started<.13
        if key!=self.current_key or blending or self.transition_from is not None:
            cached=self.image_cache.get(visual_key)
            if cached is None:
                im=compose_pose(self.skin,pose,elapsed,include_habitat=False)
                ns=self.make_nsimage(im)
                keyboard_hit=None
                if state=='keyboard':
                    animal=compose_pose(self.skin,pose,elapsed,include_habitat=False,include_keyboard=False)
                    keyboard_hit=SpriteHitRegion(animal,PANEL)
                self.image_cache[visual_key]=(ns,im,keyboard_hit)
                if len(self.image_cache)>80:self.image_cache.popitem(last=False)
            else:
                self.image_cache.move_to_end(visual_key)
                ns,im,keyboard_hit=cached
            if blending:
                t=min(1,(now-self.transition_started)/.13)
                im=blend_rgba(self.transition_from,im,t)
                ns=self.make_nsimage(im)
            else:self.transition_from=None
            self.last_base_sprite=im
            previous_offset=self.render_offset
            self.render_offset=Point(0,0)
            if occlusion is not None:
                if state=='peek':
                    # Peekaboo is the ONLY intentional clipping effect.
                    im=window_occlusion(im,pose,occlusion,PANEL);ns=self.make_nsimage(im)
                else:
                    q=fit_outside_window(im,pose,occlusion,self.engine.screen,PANEL,self.engine.attached or state=='climb')
                    if q is None:
                        # A maximized ordinary window can leave no space for
                        # an intact pet outside. Keep it accessible and whole
                        # instead of silently making its input region vanish.
                        q=keep_sprite_visible(im,pose.point,self.engine.screen,PANEL)
                        self.render_offset=Point(q.x-pose.point.x,q.y-pose.point.y)
                    else:
                        desired=Point(q.x-pose.point.x,q.y-pose.point.y)
                        # Relax extra clearance gradually, but apply newly
                        # necessary clearance immediately. Never blend inside.
                        if previous_offset.distance(Point(0,0))>desired.distance(Point(0,0)) and state!='run':
                            soft=Point(pose.point.x+.72*previous_offset.x+.28*desired.x,
                                       pose.point.y+.72*previous_offset.y+.28*desired.y)
                            if self.engine.screen.contains(soft) and not alpha_hits_window(im,soft,occlusion,PANEL):q=soft
                        self.render_offset=Point(q.x-pose.point.x,q.y-pose.point.y)
            # Habitat is decorative and click-through: only the gecko's own
            # visible alpha is allowed to consume mouse events.
            if codes or buttons or is_demo or mouse_target or targets or mouse_mix:
                # Paint the actual physical positions inside the same board
                # and apply precisely the same pose transforms. This current
                # frame is not stored in either visual/body cache.
                painted=compose_pose(self.skin,pose,elapsed,include_habitat=False,
                                     keyboard_codes=codes,mouse_buttons=buttons,keyboard_demo=is_demo,mouse_target=mouse_target,paw_targets=targets,mouse_mix=mouse_mix)
                self.view.setImage_(self.make_nsimage(painted))
                if state=='keyboard':
                    if not pose.angle and pose.scale==1 and not pose.lift:
                        # The board starts below this line. Reuse the actual
                        # painted torso alpha rather than render every limb
                        # twice; any arm over a physical key stays click-through.
                        from .key_feedback import BOARD_TOP
                        animal=painted.copy();a=animal.getchannel('A')
                        a.paste(0,(0,BOARD_TOP,animal.width,animal.height));animal.putalpha(a)
                    else:
                        animal=compose_pose(self.skin,pose,elapsed,include_habitat=False,include_keyboard=False,
                                            keyboard_codes=codes,mouse_buttons=buttons,mouse_target=mouse_target,paw_targets=targets,mouse_mix=mouse_mix)
                    keyboard_hit=SpriteHitRegion(animal,PANEL)
                self.visible_keycaps=(codes+buttons+('DEMO',)) if is_demo else (codes+buttons+('MOTION',) if mouse_target or targets or mouse_mix else codes+buttons)
            else:
                self.view.setImage_(ns)
                self.visible_keycaps=()
            # Keep ONLY the generically rendered sprite: keycaps neither
            # capture clicks nor enter the history of the body cache.
            self.current_key=key;self.current_sprite=im
            self.display_region=SpriteHitRegion(painted if (codes or buttons or is_demo or mouse_target or targets or mouse_mix) else im,PANEL)
            self.hit_region=keyboard_hit if keyboard_hit is not None else self.display_region
        # The centre of the transparent window is the contact point.
        off=self.render_offset
        self.positionPanel(Point(pose.point.x+off.x,pose.point.y+off.y))
    @objc.python_method
    def positionPanel(self,point):
        # Snap exactly once to physical backing pixels, and avoid repeating
        # setFrameOrigin for stationary sprites. Fractional motion stays in
        # the engine, not in a vibrating native window.
        from .input import snap_panel_center
        try:factor=float(self.panel.backingScaleFactor())
        except Exception:factor=1.
        point=snap_panel_center(point,factor,getattr(self,'display_region',self.hit_region),self.engine.screen)
        self.render_point=point
        origin=(point.x-PANEL/2,self.primary_top-point.y-PANEL/2)
        if origin!=self.native_origin:
            self.panel.setFrameOrigin_(origin);self.native_origin=origin
    @objc.python_method
    def make_nsimage(self,im):
        if self.raw_image_supported:
            try:
                # Native CGImage from RGBA bytes: no PNG encoding/decoding on
                # every live mouse-tracking animation frame.
                import Quartz as Q
                raw=im.tobytes();w,h=im.size
                data=NSData.dataWithBytes_length_(raw,len(raw))
                provider=Q.CGDataProviderCreateWithCFData(data)
                cg=Q.CGImageCreate(w,h,8,32,w*4,Q.CGColorSpaceCreateDeviceRGB(),
                                   Q.kCGImageAlphaLast,provider,None,False,Q.kCGRenderingIntentDefault)
                if cg is not None:
                    return A.NSImage.alloc().initWithCGImage_size_(cg,(w,h))
            except Exception:
                self.raw_image_supported=False;LOG.warning('Raw RGBA unavailable; using PNG fallback.')
        stream=io.BytesIO();im.save(stream,'PNG',compress_level=1);data=stream.getvalue()
        return A.NSImage.alloc().initWithData_(NSData.dataWithBytes_length_(data,len(data)))
    @objc.python_method
    def hit_test(self,p,padding=0.):
        if self.hidden or self.fullscreen_window or self.fullscreen_hidden or self.menu_tracking:return False
        return self.hit_region.contains(p,self.render_point,padding=padding,threshold=32)
    @objc.python_method
    def update_hit_test(self,p):
        # Four points of hysteresis keep thin, animated feet and tail
        # catchable without turning the entire transparent panel into a blocker.
        hit=(self.hit_test(p,padding=4. if self.panel_accepting else 2.5) or
             self.recent_click.allows(p,time.monotonic(),self.render_point,PANEL))
        self.setPanelAccepting(pointer_gate(active=self.pointer.active,hit=hit,
            hidden=self.hidden,fullscreen=self.fullscreen_window or self.fullscreen_hidden,
            menu_open=self.menu_tracking))
    @objc.typedSelector(b'v@:@')
    def tick_(self,timer):
        now=time.monotonic();dt=now-self.last_tick;self.last_tick=now
        if self.hidden or self.menu_tracking:return
        try:
            if now-self.last_scan>.18:
                self.active_screens,self.primary_top=screens()
                self.cached_window,self.fullscreen_window=current_front_window(physical_displays(self.primary_top))
                # Do not immediately move a manually positioned animal to the
                # other monitor merely because the same app still has focus.
                if not self.pointer.active and retain_drag_display(
                        self.manual_screen,self.manual_front_window,self.cached_window,self.active_screens):
                    self.engine.set_screen(self.manual_screen)
                elif not self.pointer.active and self.cached_window is not None:
                    self.manual_screen=None;self.manual_front_window=None
                    w=self.cached_window
                    screen=max(self.active_screens,key=lambda r:r.intersection(w).w*r.intersection(w).h)
                    self.engine.set_screen(screen)
                elif self.engine.screen not in self.active_screens:
                    self.manual_screen=None;self.manual_front_window=None
                    self.engine.set_screen(self.active_screens[0])
                self.last_scan=now
            p=cursor(self.primary_top)
            self.activity.observe_pointer(p,now)
            if now>=self.next_activity_scan:
                self.activity.observe_counts(self.read_pointer_counts(),now)
                self.next_activity_scan=now+.10
            self.last_mouse=p
            if self.fullscreen_window:
                self.keyboard_demo_start=None
                self.clear_key_feedback()
                self.renderHabitat(None)
                self.finishDrag(cancel=True)
            if self.animation_faulted:
                if self.fullscreen_window:
                    if not self.fullscreen_hidden:self.panel.orderOut_(None);self.fullscreen_hidden=True
                    self.setPanelAccepting(False)
                    return
                if self.fullscreen_hidden:
                    self.fullscreen_hidden=False;self.panel.orderFrontRegardless()
                self.update_hit_test(p)
                return
            if not self.pointer.active:
                self.detect_typing(dt,allow_animation=not self.fullscreen_window and not self.engine.fullscreen)
                # Use the actually visible alpha shape to define hover and
                # translate the cursor into logical engine coordinates.
                dizzy=getattr(self,'lift_gesture',None)
                hover=self.hit_test(p,padding=2.5) and not(dizzy and (dizzy.dizzy_at is not None or dizzy.settle_at is not None))
                logical=None if dizzy and (dizzy.dizzy_at is not None or dizzy.settle_at is not None) else (Point(p.x-self.render_offset.x,p.y-self.render_offset.y) if hover else p)
                pose=self.engine.update(dt,self.idle_seconds(now),self.cached_window,mouse=logical,hover=hover,fullscreen=self.fullscreen_window)
                # Fade via portal, then really remove the panel from this Space.
                if self.fullscreen_window and pose.opacity<=.001:
                    if not self.fullscreen_hidden:self.panel.orderOut_(None);self.fullscreen_hidden=True
                    self.setPanelAccepting(False)
                    return
                if self.fullscreen_hidden and not self.fullscreen_window:
                    self.fullscreen_hidden=False;self.current_key=None;self.transition_from=None
                    self.render(pose,now);self.panel.orderFrontRegardless()
                else:self.render(pose,now)
            elif self.pointer.moved and self.engine.dragged and now-getattr(self,'last_drag_render_at',-10.)>=1/45:
                self.render(self.engine.pose,now)
            self.update_hit_test(p)
        except Exception:self.animationError()

def main():
    # Subsequent v0.6+ launches share one lock. Older releases must still be
    # closed from their own menu; never kill an unknown Python process.
    import fcntl,tempfile
    path=Path(tempfile.gettempdir())/f"mochi-gecko-{os.getuid()}.lock"
    lock=open(path,'a')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        print('Mochi is already running. Quit it via its menu first.')
        lock.close();return
    logging.basicConfig(level=logging.INFO)
    app=A.NSApplication.sharedApplication()
    app.setActivationPolicy_(A.NSApplicationActivationPolicyAccessory)
    delegate=Controller.alloc().init()
    app.setDelegate_(delegate)
    app.run()
