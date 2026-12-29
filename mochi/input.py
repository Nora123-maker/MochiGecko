"""Display-coordinate input helpers, independent of AppKit.

Only local pointer coordinates and an already rendered alpha channel are used.
The native layer never installs a global event tap or records input content.
"""
from __future__ import annotations
from dataclasses import dataclass
from math import ceil, floor, isfinite
from PIL import Image
from .engine import Point


class SpriteHitRegion:
    """Click only the visible sprite, with a tiny edge allowance.

    Evaluate against the image actually presented to the user, not the
    unshifted engine pose or an unoccluded source texture. The allowance is in
    display points and remains bounded by the actual overlay panel.
    """
    def __init__(self, image: Image.Image | None, panel_size: float):
        self.panel_size=float(panel_size)
        self.alpha=image.getchannel('A') if image is not None else None
        self.bounds=self.alpha.getbbox() if self.alpha is not None else None
        self.pixels=self.alpha.load() if self.alpha is not None else None

    def contains(self, pointer: Point, center: Point | None, *,
                 padding: float=0., threshold: int=40) -> bool:
        if center is None or self.alpha is None or self.bounds is None:
            return False
        if not all(isfinite(v) for v in (pointer.x,pointer.y,center.x,center.y)):
            return False
        w,h=self.alpha.size
        fx=(pointer.x-center.x)/self.panel_size*w+w/2
        fy=(pointer.y-center.y)/self.panel_size*h+h/2
        # floor alone is not sufficient at the negative edge; reject before
        # integer conversion and never catch events outside the NSPanel.
        if not (0<=fx<w and 0<=fy<h):return False
        x,y=floor(fx),floor(fy)
        if self.pixels[x,y]>=threshold:return True
        if padding<=0:return False
        rx=min(ceil(padding*w/self.panel_size),16)
        ry=min(ceil(padding*h/self.panel_size),16)
        if rx<=0 or ry<=0:return False
        l,t,r,b=self.bounds
        if x+rx<l or x-rx>=r or y+ry<t or y-ry>=b:return False
        for iy in range(max(t,y-ry),min(b,y+ry+1)):
            dy=(iy-y)/ry
            for ix in range(max(l,x-rx),min(r,x+rx+1)):
                if ((ix-x)/rx)**2+dy**2<=1 and self.pixels[ix,iy]>=threshold:
                    return True
        return False


@dataclass
class PointerCapture:
    """One local left-button gesture, with a recoverable terminal state."""
    origin: Point | None=None
    center: Point | None=None
    started: float=0.
    moved: bool=False
    missing_since: float | None=None

    @property
    def active(self):return self.origin is not None

    def begin(self, pointer: Point, displayed_center: Point, now: float):
        if self.active:return False
        self.origin=pointer;self.center=displayed_center;self.started=now
        self.moved=False;self.missing_since=None
        return True

    def move(self, pointer: Point, threshold: float=4.) -> Point | None:
        if not self.active:return None
        if not self.moved and pointer.distance(self.origin)<=threshold:return None
        self.moved=True
        return Point(self.center.x+(pointer.x-self.origin.x),
                     self.center.y+(pointer.y-self.origin.y))

    def missing_release(self, pressed: bool, now: float) -> bool:
        """Recover only a locally captured gesture if mouse-up was lost.

        Wait for a stable released state and allow normal AppKit delivery
        first. A global mouse press never initiates a capture.
        """
        if not self.active:return False
        if pressed:
            self.missing_since=None
            return False
        if self.missing_since is None:self.missing_since=now
        return now-self.started>=.07 and now-self.missing_since>=.025

    def finish(self) -> str | None:
        if not self.active:return None
        result='drag' if self.moved else 'click'
        self.origin=self.center=None;self.moved=False;self.missing_since=None
        return result


def pointer_gate(*, active: bool, hit: bool, hidden: bool=False,
                 fullscreen: bool=False, menu_open: bool=False) -> bool:
    """Return True only if the panel may receive mouse events."""
    if hidden or fullscreen or menu_open:return False
    return active or hit


def retain_drag_display(screen, drag_window, active_window, displays):
    """Preserve the user's chosen display until a real new window is focused."""
    return screen is not None and screen in displays and (
        active_window is None or active_window==drag_window)


def keep_sprite_visible(image: Image.Image, center: Point, screen, panel_size: float) -> Point:
    """Conservative whole-sprite fallback when no space outside a window fits."""
    box=image.getchannel('A').getbbox()
    if box is None:return screen.clamp(center)
    w,h=image.size
    left=(box[0]-w/2)*panel_size/w;right=(box[2]-w/2)*panel_size/w
    top=(box[1]-h/2)*panel_size/h;bottom=(box[3]-h/2)*panel_size/h
    lo_x,hi_x=screen.x-left,screen.right-right
    lo_y,hi_y=screen.y-top,screen.bottom-bottom
    x=max(lo_x,min(hi_x,center.x)) if lo_x<=hi_x else (lo_x+hi_x)/2
    y=max(lo_y,min(hi_y,center.y)) if lo_y<=hi_y else (lo_y+hi_y)/2
    return Point(x,y)


def wants_window_occlusion(*, has_window:bool, dragging:bool, free_roam:bool,
                           state:str, attached:bool, has_path:bool,
                           exploring:bool, distance_home:float) -> bool:
    if not has_window or dragging or free_roam or state=='keyboard':return False
    return attached or has_path or (
        exploring and state in ('walk','run','align','dock','climb','peek','track','stroke')
        and distance_home>35)


@dataclass
class IdleActivity:
    """Monotonic physical activity clock; rendering cannot reset this clock.

    Only changes in pointer coordinates or aggregate hardware-event counters
    (no button identities per event, key codes, or text) update last_activity.
    """
    last_activity: float
    anchor: Point | None=None
    counters: tuple | None=None

    def mark(self,now):
        self.last_activity=max(self.last_activity,float(now))

    def observe_pointer(self,pointer,now,threshold=2.):
        if self.anchor is None:
            self.anchor=pointer
            return False
        # Accumulate tiny movements instead of comparing each individual
        # sampled frame; slow deliberate cursor movement still counts.
        if pointer.distance(self.anchor)<threshold:return False
        self.anchor=pointer
        self.mark(now)
        return True

    def observe_counts(self,counts,now):
        prior=self.counters
        self.counters=tuple(counts)
        if prior is None:return False
        changed=any(old is not None and new is not None and old!=new
                    for old,new in zip(prior,self.counters))
        if changed:self.mark(now)
        return changed

    def seconds(self,now):
        return max(0.,float(now)-self.last_activity)


@dataclass
class RecentClick:
    """A tiny, time-limited second-click latch for a hopping pet."""
    point: Point | None=None
    when: float=0.

    def record(self,point,when):
        self.point=point;self.when=when

    def clear(self):self.point=None

    def allows(self,pointer,now,center,panel_size):
        if self.point is None or center is None:return False
        age=now-self.when
        return (0<=age<=.35 and pointer.distance(self.point)<=5. and
                abs(pointer.x-center.x)<panel_size/2 and
                abs(pointer.y-center.y)<panel_size/2)


def snap_panel_center(point,backing_scale,region=None,screen=None):
    """Snap once to backing pixels without changing the logical simulation."""
    from .engine import Point
    factor=max(1.,float(backing_scale))
    x=round(point.x*factor)/factor;y=round(point.y*factor)/factor
    if region is not None and screen is not None and region.bounds is not None:
        l,t,r,b=region.bounds;w,h=region.alpha.size;size=region.panel_size
        lo_x=screen.x-(l-w/2)*size/w;hi_x=screen.right-(r-w/2)*size/w
        lo_y=screen.y-(t-h/2)*size/h;hi_y=screen.bottom-(b-h/2)*size/h
        # Only correct round-off that would push an originally visible
        # sprite over the display boundary. Intentional edge/drag poses
        # retain their own geometry.
        def inside(value,rounded,lo,hi):
            if lo-1e-7<=value<=hi+1e-7:
                if rounded<lo:return ceil(lo*factor)/factor
                if rounded>hi:return floor(hi*factor)/factor
            return rounded
        x=inside(point.x,x,lo_x,hi_x);y=inside(point.y,y,lo_y,hi_y)
    return Point(x,y)
