"""Platform-independent pet behavior. Screen coordinates grow right and down."""
from dataclasses import dataclass, replace
from math import hypot, sin, cos, pi, atan2
from enum import Enum
from bisect import bisect_left
import random

@dataclass(frozen=True)
class Point:
    x: float
    y: float
    def distance(self, other): return hypot(self.x-other.x, self.y-other.y)

@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    w: float
    h: float
    @property
    def right(self): return self.x+self.w
    @property
    def bottom(self): return self.y+self.h
    @property
    def perimeter(self): return 2*(self.w+self.h)
    def valid(self): return self.w>0 and self.h>0
    def contains(self,p): return self.x<=p.x<=self.right and self.y<=p.y<=self.bottom
    def clamp(self,p): return Point(min(self.right,max(self.x,p.x)),min(self.bottom,max(self.y,p.y)))
    def inset(self,n):
        n=min(n,max(0,(min(self.w,self.h)-1)/2))
        return Rect(self.x+n,self.y+n,self.w-2*n,self.h-2*n)
    def expanded(self,n):return Rect(self.x-n,self.y-n,self.w+2*n,self.h+2*n)
    def intersection(self,o):
        x,y=max(self.x,o.x),max(self.y,o.y)
        return Rect(x,y,max(0,min(self.right,o.right)-x),max(0,min(self.bottom,o.bottom)-y))
    def on_perimeter(self,s):
        """Clockwise square path, retained for geometry tests."""
        if not self.valid(): return Point(self.x,self.y),0
        s=s%self.perimeter
        if s<self.w: return Point(self.x+s,self.y),0
        s-=self.w
        if s<self.h: return Point(self.right,self.y+s),-90
        s-=self.h
        if s<self.w: return Point(self.right-s,self.bottom),180
        s-=self.w
        return Point(self.x,self.bottom-s),90
    def nearest_perimeter(self,p):
        q=self.clamp(p)
        candidates=[(Point(q.x,self.y),q.x-self.x),
                    (Point(self.right,q.y),self.w+q.y-self.y),
                    (Point(q.x,self.bottom),self.w+self.h+self.right-q.x),
                    (Point(self.x,q.y),2*self.w+self.h+self.bottom-q.y)]
        return min(candidates,key=lambda a:a[0].distance(p))

@dataclass(frozen=True)
class RoundedPath:
    """Eight-segment perimeter: straight sides and tangent quarter circles."""
    rect: Rect
    radius: float=32.0
    @property
    def closed(self):return True
    @property
    def r(self):return min(self.radius,self.rect.w/3,self.rect.h/3)
    @property
    def length(self):
        r=self.r
        return 2*(self.rect.w+self.rect.h-4*r)+2*pi*r
    def at(self,s):
        b=self.rect;r=self.r; w=b.w-2*r;h=b.h-2*r;arc=pi*r/2
        s=s%self.length
        # All four arcs use consistent angular velocity around the corner.
        segs=[(w,lambda v:(Point(b.x+r+v,b.y),0)),
              (arc,lambda v:self._arc(b.right-r,b.y+r,-90,v)),
              (h,lambda v:(Point(b.right,b.y+r+v),-90)),
              (arc,lambda v:self._arc(b.right-r,b.bottom-r,0,v)),
              (w,lambda v:(Point(b.right-r-v,b.bottom),-180)),
              (arc,lambda v:self._arc(b.x+r,b.bottom-r,90,v)),
              (h,lambda v:(Point(b.x,b.bottom-r-v),-270)),
              (arc,lambda v:self._arc(b.x+r,b.y+r,180,v))]
        for length,fn in segs:
            if s<=length:return fn(s)
            s-=length
        return Point(b.x+r,b.y),0
    def _arc(self,cx,cy,start,dist):
        a=start+dist/self.r*180/pi
        return Point(cx+self.r*cos(a*pi/180),cy+self.r*sin(a*pi/180)),-(a+90)
    def nearest(self,p):
        # Coarse search then refine along the locally closest arc/edge.
        n=100; step=self.length/n
        s=min(range(n),key=lambda i:self.at(i*step)[0].distance(p))*step
        for _ in range(5):
            choices=(s-step,s,s+step)
            s=min(choices,key=lambda v:self.at(v)[0].distance(p))
            step/=2
        return s%self.length

@dataclass(frozen=True)
class EdgeSpan:
    """A contiguous visible portion of the REAL exterior path, not an
    intersection polygon that creates new edges inside the actual window."""
    base: RoundedPath
    start: float
    length: float
    @property
    def rect(self):return self.base.rect
    @property
    def closed(self):return False
    def at(self,s):return self.base.at(self.start+max(0,min(self.length,s)))
    def nearest(self,p):
        n=max(2,int(self.length/8))
        step=self.length/n
        v=min(range(n+1),key=lambda i:self.at(i*step)[0].distance(p))*step
        for _ in range(5):
            step/=2
            v=min((max(0,v-step),v,min(self.length,v+step)),key=lambda x:self.at(x)[0].distance(p))
        return v

def visible_exterior(window,screen,origin,margin=95.):
    # Arc centres are the real window corners. Every point of the path is on
    # or OUTSIDE the original window, including all four rounded turns.
    if window is None:return RoundedPath(screen.inset(margin))
    if not window.valid() or not window.intersection(screen).valid():return None
    r=38.
    path=RoundedPath(window.expanded(r),radius=r)
    safe=screen.inset(margin)
    if safe.contains(Point(path.rect.x,path.rect.y)) and safe.contains(Point(path.rect.right,path.rect.bottom)):return path
    n=max(120,int(path.length/4))
    step=path.length/n
    valid=[safe.contains(path.at(i*step)[0]) for i in range(n)]
    if all(valid):return path
    if not any(valid):return None
    # Start from an invalid sample; this joins across the parametric seam.
    off=valid.index(False)
    spans=[];start=None
    for i in range(off+1,off+n+1):
        is_valid=valid[i%n]
        if is_valid and start is None:start=i*step
        elif not is_valid and start is not None:
            length=(i-1)*step-start
            if length>=20:spans.append(EdgeSpan(path,start,length))
            start=None
    if not spans:return None
    return min(spans,key=lambda sp:sp.at(sp.nearest(origin))[0].distance(origin))

def crosses_window(a,b,r):
    """Liang-Barsky clipping against the open window interior."""
    if r is None:return False
    inner=r.inset(.5)
    dx,dy=b.x-a.x,b.y-a.y;lo,hi=0.,1.
    for p,q in ((-dx,a.x-inner.x),(dx,inner.right-a.x),(-dy,a.y-inner.y),(dy,inner.bottom-a.y)):
        if abs(p)<1e-8:
            if q<0:return False
        elif p<0:lo=max(lo,q/p)
        else:hi=min(hi,q/p)
        if lo>hi:return False
    return True

def approach_route(origin,target,window,screen):
    """Shortest visible polyline around a window, with no segment crossing its
    interior. No teleport if a safe route exists."""
    if not screen.contains(origin) or not screen.contains(target):return None
    if window is None:return [target]
    if window.contains(origin):return None
    if not crosses_window(origin,target,window):return [target]
    b=window.expanded(9)
    nodes=[origin,target]+[q for q in (Point(b.x,b.y),Point(b.right,b.y),Point(b.right,b.bottom),Point(b.x,b.bottom)) if screen.contains(q)]
    distances=[float('inf')]*len(nodes);prev=[None]*len(nodes);distances[0]=0.
    remaining=set(range(len(nodes)))
    while remaining:
        u=min(remaining,key=lambda n:distances[n]);remaining.remove(u)
        if u==1:break
        if distances[u]==float('inf'):return None
        for v in remaining:
            if not crosses_window(nodes[u],nodes[v],window):
                d=distances[u]+nodes[u].distance(nodes[v])
                if d<distances[v]:distances[v]=d;prev[v]=u
    if prev[1] is None:return None
    route=[];v=1
    while v:
        route.append(nodes[v]);v=prev[v]
    return list(reversed(route))

def outward(angle):
    a=angle*pi/180
    return Point(-sin(a),-cos(a))


class CrawlCurve:
    """Arc-length table for cubic Bézier paths. A moving turn, never a spin."""
    def __init__(self,p0,p1,p2,p3):
        self.control=(p0,p1,p2,p3)
        self.samples=[self._at(i/100) for i in range(101)]
        self.arc=[0.]
        for a,b in zip(self.samples,self.samples[1:]):self.arc.append(self.arc[-1]+a.distance(b))
        self.length=self.arc[-1]
    def _at(self,t):
        q=self.control;u=1-t;w=(u*u*u,3*u*u*t,3*u*t*t,t*t*t)
        return Point(sum(p.x*k for p,k in zip(q,w)),sum(p.y*k for p,k in zip(q,w)))
    def at(self,s):
        if s<=0:return self.samples[0]
        if s>=self.length:return self.samples[-1]
        i=bisect_left(self.arc,s)
        a,b=self.samples[i-1],self.samples[i]
        f=(s-self.arc[i-1])/max(.00001,self.arc[i]-self.arc[i-1])
        return Point(a.x+(b.x-a.x)*f,a.y+(b.y-a.y)*f)

def docking_plan(origin,path,window,screen):
    """Join the outside contour through a moving S-curve with tangent entry.
    Unlike v0.8 there is no staging-point stop, in-place rotation, or
    perpendicular slide into the window."""
    if not path or window is None:return None
    obstacle=window.expanded(60)
    if obstacle.contains(origin):return None
    safe=screen.inset(45)
    candidates=[];n=max(16,int(path.length/22))
    for i in range(n+1):
        progress=path.length*i/n;q,a=path.at(progress)
        if abs((a+45)%90-45)>1.:continue
        normal=outward(a)
        rad=a*pi/180;tan=Point(cos(rad),-sin(rad))
        for direction in (1,-1):
            T=Point(tan.x*direction,tan.y*direction)
            for length in (90.,66.,44.):
                depth=37.
                stage=Point(q.x+normal.x*depth-T.x*length,q.y+normal.y*depth-T.y*length)
                lead=Point(stage.x-T.x*22,stage.y-T.y*22)
                if not safe.contains(stage) or not safe.contains(lead) or obstacle.contains(stage) or obstacle.contains(lead):continue
                route=approach_route(origin,lead,obstacle,screen)
                if not route or crosses_window(lead,stage,obstacle):continue
                p1=Point(stage.x+T.x*length*.42,stage.y+T.y*length*.42)
                p2=Point(q.x-T.x*length*.42,q.y-T.y*length*.42)
                curve=CrawlCurve(stage,p1,p2,q)
                if any(window.contains(p) for p in curve.samples):continue
                if any(not screen.contains(p) for p in curve.samples):continue
                full=tuple(route+[stage])
                distance=sum(x.distance(y) for x,y in zip([origin]+list(full),full))
                score=distance+curve.length*.85
                candidates.append((score,progress,q,a,stage,full,obstacle,direction,curve))
                break
    return min(candidates,key=lambda x:x[0])[1:] if candidates else None

def select_main_window(candidates,displays):
    """Ignore small transient layer-zero popup/helper windows. Retain ordering
    among substantial actual app windows rather than blindly choosing the first."""
    scored=[]
    for rect in candidates:
        area=max((rect.intersection(d).w*rect.intersection(d).h for d in displays),default=rect.w*rect.h)
        if area>=140*100:scored.append((rect,area))
    if not scored:return None
    largest=max(area for _,area in scored)
    return next(rect for rect,area in scored if area>=.32*largest)

def covers_display(window,displays,tolerance=8.):
    """Use physical display bounds, not visibleFrame (which excludes Dock
    and the menu bar); fullscreen-sized windows get priority over a pet."""
    if window is None:return False
    return any(window.x<=d.x+tolerance and window.y<=d.y+tolerance
               and window.right>=d.right-tolerance and window.bottom>=d.bottom-tolerance
               for d in displays)


def step_toward(p,q,d):
    distance=p.distance(q)
    if distance<=d or distance<0.001:return q
    return Point(p.x+(q.x-p.x)*d/distance,p.y+(q.y-p.y)*d/distance)

def ease(t):return max(0,min(1,t))**2*(3-2*max(0,min(1,t)))
def turn_toward(current,target,amount):
    delta=(target-current+180)%360-180
    return current+max(-amount,min(amount,delta))

class Mode(str,Enum):
    AUTO='auto'
    ROAM='roam'
    FOCUS='focus'
    FOLLOW='follow'
    PAUSE='pause'

@dataclass(frozen=True)
class Pose:
    point: Point
    state: str
    angle: float=0
    flip: bool=False
    opacity: float=1.0
    scale: float=1.0
    tap: int=0
    effect: float=0.0  # local portal ring intensity
    lift: float=0.0    # click hop; contact point is unchanged
    phase: float=0.0   # time within the current expressive animation
    look_x: float=0.0   # local cursor bearing, normalized
    look_y: float=0.0
    gait: float=0.0    # stride phase driven by travelled distance
    reach: float=0.0  # independent paw engagement
    tail: float=0.0   # continuous joint angle, normalized
    stride: float=0.0 # local step intensity, proportional to real motion
    locomotion: float=0.0 # continuous blend between planted, walk and sprint
    profile: bool=False # articulated climbing body, including ledge rests
    heading: float=None # actual centre-of-body travel heading, screen clockwise
    front_bend: float=0.0 # shoulders and head lead a turning body
    rear_bend: float=0.0 # hips and tail lag behind
    tail_tip: float=0.0 # independent distal curl/flick
    ledge: str='' # window / screen side-on contact
    free_roam: bool=False # explicitly allowed to cross desktop content
    side_gait: float=None # independent distance-driven ledge stride phase
    tree: Point=None # fixed habitat base, rendered only near the pet

class Gecko:
    PORTAL_TIME=.36
    FEED_TIME=2.0
    GROOM_TIME=1.8
    HABITAT_IDLE=270.0
    IDLE_ACTIONS={'idle_tail':2.8,'idle_scan':2.5,'idle_stretch':2.0,'idle_eye':1.8}
    def __init__(self,screen, *, delay=20.0, speed=62.0, margin=95.0, seed=None):
        self.screen=screen; self.delay=delay; self.speed=speed; self.run_speed=max(118.,speed*2.15); self.margin=margin
        self.mode=Mode.AUTO
        self.home_point=None
        self.pose=Pose(self.home(),'idle')
        self.path=None; self.progress=0.; self.attached=False
        self.dragged=False; self.rest_at_drag=False; self.interaction_until=-1.; self.follow_hold_until=-1.
        self.rng=random.Random(seed)
        # Independent random stream: idle variety cannot change routes.
        self.idle_rng=random.Random(seed)
        self.idle_action=None;self.idle_action_start=None;self.idle_action_point=None
        self.idle_action_due=None;self.idle_action_last=None;self.idle_actions_bag=[]
        self.clock=0.;self.real_clock=0.;self.key_until=-1;self.keyboard_until=-1;self.key_time=-10; self.tap_index=0
        self.portal_elapsed=None; self.portal_start=None;self.portal_target=None;self.portal_angle=0.
        self.route_key=None;self.route_cache=None;self.last_window=None
        self.fullscreen=False;self.fullscreen_time=0.;self.fullscreen_pose=None;self.reappear_time=None
        self.peek_start=None;self.next_peek=None;self.peek_anchor=None
        self.groom_start=None;self.next_groom=None
        self.pause_until=-1; self.break_at=2.8; self.direction=1;self.pending_reverse=False
        self.velocity=0.;self.target_speed=speed
        self.petted_until=-1;self.hover_until=-1
        self.last_cursor=None; self.still_cursor_time=0.
        self.motion_cursor=None;self.motion_cursor_speed=0.;self.follow_active=False;self.follow_running=False
        self.nuzzle_start=None;self.nuzzle_flip=False;self.nuzzle_angle=0.;self.hover_latched=False;self.next_nuzzle_time=0.
        self.feed_start=None;self.manual_feed=False;self.next_feed=None;self.mouse_return_until=-1
        self.look_x=0.;self.look_y=0.;self.gait=0.;self.side_gait=0.;self.shake=0.;self.hunt_start=None;self.hunt_ready=0.
        self.last_delta=None;self.last_hover=-10.
        self.reach=0.;self.tail_phase=0.;self.tail_speed=3.1;self.track_until=-1.;self.stride=0.
        self.hunt_streak=0;self.angry_since=None;self.angry_leave_since=None
        self.anger_cooldown_until=-1.;self.anger_cooldown_leave_since=None
        self.shake_samples=[];self.shake_contact_until=-1.
        self.approach_key=None;self.approach_points=[];self.approach_phase=None
        self.dock_target=None;self.dock_angle=0.;self.dock_stage=None;self.dock_obstacle=None;self.locomotion=0.
        self.join_curve=None;self.join_s=0.;self.join_direction=1
        self.turn_curve=None;self.turn_s=0.;self.turn_end=0.;self.turn_direction=1
        self.body_heading=None;self.front_heading=None;self.rear_heading=None
        self.tail_tip=0.;self.last_tail_flick=-10.;self.tail_flick_at=4.
        self.free_roam=False;self.screen_edge=False;self.free_target=None;self.free_pause=0.;self.free_since=None
        self.desktop_preview_until=-1.
        self.tree_stage=None;self.tree_base=None;self.tree_curve=None;self.tree_s=0.;self.tree_sleep_since=None
        self.tree_block_until=-1.;self.habitat_preview_until=-1.;self.habitat_grace_until=-1.
        self.encounter_since=None;self.encounter_last=-10.;self.encounter_index=0;self.encounter_played=False
        self.social_action=None;self.social_start=0.;self.cursor_speed=0.;self.click_count=0
    def home(self):
        if self.home_point is not None:return self.screen.clamp(self.home_point)
        return Point(self.screen.right-min(100,self.screen.w/2),self.screen.bottom-min(10,self.screen.h/2))
    def set_home(self,p=None):
        self._clear_idle_action()
        self.home_point=self.screen.clamp(p or self.pose.point)
    def reset_home(self):self._clear_idle_action();self.home_point=None
    def _clear_route(self):
        """Invalidate every route-dependent timer, not just the current path.
        A stale U-turn or portal destination must never resurrect after drag,
        a display change, a mode switch, or entering fullscreen.
        """
        self.path=None;self.attached=False;self.route_key=None;self.route_cache=None
        self.approach_key=None;self.approach_points=[];self.approach_phase=None
        self.dock_target=None;self.dock_stage=None;self.dock_obstacle=None
        self.turn_curve=None;self.join_curve=None;self.join_s=0.;self.turn_s=0.
        self.portal_elapsed=None;self.portal_target=None;self.portal_start=None
        self.free_target=None;self.free_pause=0.;self.screen_edge=False
        self.velocity=0.;self.pending_reverse=False;self.pause_until=-1.;self.groom_start=None
    def _clear_gestures(self):
        self._clear_idle_action()
        self.encounter_since=None;self.encounter_played=False;self.social_action=None
        self.feed_start=None;self.manual_feed=False;self.nuzzle_start=None
        self.hunt_start=None;self.peek_start=None;self.peek_anchor=None;self.groom_start=None;self.hover_latched=False
        self.shake=0.;self.track_until=-1.;self.hover_until=-1.;self.petted_until=-1.
        self._clear_anger()
        self.cursor_speed=0.;self.still_cursor_time=0.;self.last_cursor=None;self.last_delta=None;self.follow_hold_until=-1.
        self.motion_cursor=None;self.motion_cursor_speed=0.;self.follow_active=False;self.follow_running=False
    def _clear_anger(self):
        self.hunt_streak=0;self.angry_since=None;self.angry_leave_since=None
        self.anger_cooldown_until=-1.;self.anger_cooldown_leave_since=None
        self.shake=0.;self.shake_samples=[];self.shake_contact_until=-1.
    def _record_shake(self,mouse,moved,dt,near):
        """Recognize a local oscillation, including motion during a hunt.

        The desktop loop samples pointer position, not all hardware events.
        Use a short rolling window of *sampled* movements rather than counting
        whole animations. Ignore slow drift, isolated swipes, and far-away
        movement. A contact latch covers missed alpha hits at sweep extremes.
        """
        now=self.real_clock
        if near:self.shake_contact_until=now+.55
        local=(mouse is not None and mouse.distance(self.pose.point)<165 and
               (near or now<=self.shake_contact_until or self.hunt_start is not None))
        self.shake_samples=[v for v in self.shake_samples if now-v[0]<=.90]
        if not local:
            self.shake_samples=[];return False,False
        if self.shake_samples and now-self.shake_samples[-1][0]>.24:
            self.shake_samples=[]
        if dt<=0. or self.last_cursor is None or moved<5. or moved/dt<140.:
            return local,False
        dx=mouse.x-self.last_cursor.x;dy=mouse.y-self.last_cursor.y
        prior=self.shake_samples[-1] if self.shake_samples else None
        reverse=bool(prior and (dx*prior[1]+dy*prior[2])<-.12*moved*prior[3])
        self.shake_samples.append((now,dx,dy,moved,reverse))
        return local,reverse
    def _persistent_shake(self):
        """At least three reversals distributed over a sustained burst."""
        samples=self.shake_samples
        return (len(samples)>=6 and samples[-1][0]-samples[0][0]>=.42
                and self.real_clock-samples[-1][0]<=.18
                and sum(v[3] for v in samples)>=70.
                and sum(v[4] for v in samples)>=3)
    def _start_anger(self,mouse,moved):
        self.hunt_start=None;self.hunt_ready=self.clock+.3
        self.shake=0.;self.shake_samples=[];self.angry_since=self.real_clock
        self.angry_leave_since=None;self.encounter_played=True
        self.social_action=None
        return self._angry_pose(mouse,moved)
    def _anger_rest(self):
        self.velocity=0.
        self.pose=Pose(self.pose.point,'track' if self.attached else 'idle')
        return self.pose
    def _angry_pose(self,mouse,moved):
        """The angry expression always expires after six monotonic seconds.

        Pointer shaking cannot restart its deadline. A genuine departure can
        calm it sooner; if the pointer stays, suppress social gestures for
        another five seconds and consume this visit's automatic greeting.
        """
        if self.angry_since is None:return None
        now=self.real_clock;age=now-self.angry_since
        if mouse is not None and mouse.distance(self.pose.point)>150:
            if self.angry_leave_since is None:self.angry_leave_since=now
        else:self.angry_leave_since=None
        departed=self.angry_leave_since is not None and now-self.angry_leave_since>=.8
        if departed or age>=6.:
            self._clear_anger();self.social_action=None;self.hover_until=-1.
            if departed:
                self.encounter_since=None;self.encounter_played=False
            else:
                self.anger_cooldown_until=now+5.
                self.encounter_played=True
            return self._anger_rest()
        self.velocity=0.
        self.pose=Pose(self.pose.point,'angry',phase=min(1.,age/6.))
        return self.pose
    def _anger_refractory(self,mouse):
        """A parked cursor cannot replay a greeting immediately after anger."""
        if self.anger_cooldown_until<0:return None
        now=self.real_clock
        if mouse is not None and mouse.distance(self.pose.point)>150:
            if self.anger_cooldown_leave_since is None:self.anger_cooldown_leave_since=now
        else:self.anger_cooldown_leave_since=None
        departed=(self.anger_cooldown_leave_since is not None and
                  now-self.anger_cooldown_leave_since>=.8)
        self.shake=0.;self.shake_samples=[];self.hunt_streak=0;self.social_action=None
        self.encounter_played=True
        if departed:
            self.anger_cooldown_until=-1.;self.anger_cooldown_leave_since=None
            self.encounter_since=None;self.encounter_played=False
            return self._anger_rest()
        if now>=self.anger_cooldown_until:
            self.anger_cooldown_until=-1.;self.anger_cooldown_leave_since=None
        return self._anger_rest()
    def set_mode(self,mode):
        self.mode=Mode(mode);self.desktop_preview_until=-1.;self._clear_tree();self._clear_route();self._clear_gestures()
        if self.pose.state=='angry':self._anger_rest()
        self.rest_at_drag=False;self.body_heading=None;self.front_heading=None;self.rear_heading=None
        self.free_roam=False;self.free_since=None;self.interaction_until=-1.
        # Pause freezes the present visible pose; it must not freeze a half-hidden
        # portal forever. Fullscreen still owns its own fade/hide logic.
        if not self.fullscreen and self.pose.opacity<1.:
            self.pose=replace(self.pose,opacity=1.,scale=1.,effect=0.)
    def set_screen(self,screen):
        if screen!=self.screen:
            self.screen=screen;self._clear_tree();self._clear_route();self._clear_gestures()
            self.body_heading=None;self.front_heading=None;self.rear_heading=None
            self.pose=Pose(screen.clamp(self.pose.point),'idle')
            if self.fullscreen_pose is not None:
                self.fullscreen_pose=replace(self.fullscreen_pose,point=screen.clamp(self.fullscreen_pose.point))
    def drag(self,p):
        self.dragged=True;self.desktop_preview_until=-1.;self._clear_tree();self._clear_route();self._clear_gestures()
        self.reappear_time=None;self.keyboard_until=-1.;self.key_until=-1.
        self.body_heading=None;self.front_heading=None;self.rear_heading=None
        self.locomotion=0.;self.stride=0.
        self.pose=Pose(self.screen.clamp(p),'idle')
        return self.pose
    def release(self,set_home=False):
        self.dragged=False;self.rest_at_drag=True
        # Even in always-explore mode let the user finish positioning the pet.
        # Hover interactions still run during this brief grace period.
        self.interaction_until=self.clock+1.5
        if set_home:self.set_home()
    def pet(self):
        """Click on the pet, not a global click. A little hop for half a second."""
        if self.mode==Mode.PAUSE or self.fullscreen:return
        self._clear_idle_action()
        self.desktop_preview_until=-1.;self._clear_tree();self._clear_anger();self.click_count+=1;self.petted_until=self.clock+.65
        self.interaction_until=max(self.interaction_until,self.clock+.85)
        self.velocity=0
        self.pause_until=max(self.pause_until,self.clock+.7)
        self.feed_start=None;self.manual_feed=False;self.peek_start=None;self.peek_anchor=None;self.hunt_start=None;self.groom_start=None
        self.social_action=None;self.hover_until=-1.
        # Stop an unfinished curve on a click. Keep an established ledge
        # attachment, but recompute an interrupted route before moving again.
        if self.turn_curve is not None or self.approach_phase is not None:
            self._clear_route()
        if self.portal_elapsed is not None:
            self._clear_route()
            self.pose=replace(self.pose,opacity=1.,scale=1.,effect=0.)
    def keypress(self,count=1):
        """Only an aggregate count; callers never supply a key code or character."""
        if count<=0 or self.fullscreen or self.dragged:return
        self._clear_idle_action()
        self.desktop_preview_until=-1.;self._clear_tree();self._clear_anger();self.peek_start=None;self.peek_anchor=None;self.social_action=None;self.encounter_since=None;self.interaction_until=-1.;self.petted_until=-1.
        if self.portal_elapsed is not None and self.portal_target is not None:self._start_portal()
        self.key_until=max(self.key_until,self.clock+.20)
        self.key_time=self.clock;self.keyboard_until=self.clock+1.2
        self.feed_start=None;self.manual_feed=False;self.nuzzle_start=None;self.hunt_start=None;self.groom_start=None
        self.tap_index=(self.tap_index+count)%2
        if self.mode!=Mode.PAUSE and not self.dragged and self.portal_elapsed is None and self.pose.point.distance(self.home())>2:
            self._start_portal()
            self.key_until=max(self.key_until,self.clock+self.PORTAL_TIME+.18)
            self.keyboard_until=max(self.keyboard_until,self.clock+self.PORTAL_TIME+1.1)
    def _start_portal(self,target=None,angle=0.):
        self._clear_idle_action()
        self.portal_elapsed=0.;self.portal_start=self.pose
        self.portal_target=target;self.portal_angle=angle
        self.attached=False;self.approach_key=None;self.approach_points=[];self.approach_phase=None
        self.social_action=None;self.encounter_since=None;self.turn_curve=None;self.join_curve=None
        if target is None:self.path=None
        self.rest_at_drag=False;self.velocity=0
        self.feed_start=None;self.nuzzle_start=None;self.hunt_start=None;self.peek_start=None;self.peek_anchor=None;self.groom_start=None
    def _portal(self,dt):
        self.portal_elapsed+=dt
        half=self.PORTAL_TIME/2
        dest=self.portal_target if self.portal_target is not None else self.home()
        angle=self.portal_angle if self.portal_target is not None else 0.
        if self.portal_elapsed>=self.PORTAL_TIME:
            self.portal_elapsed=None
            if self.portal_target is not None:
                self.attached=True
                self.break_at=self.clock+self.rng.uniform(1.9,5.8)
                self.pose=Pose(dest,'idle',angle,self.direction<0)
                self.portal_target=None
            else:
                if self.clock<self.keyboard_until:self.key_time=self.clock
                self.pose=Pose(dest,'keyboard' if self.clock<self.keyboard_until else 'idle',tap=self.tap_index,phase=max(0,self.clock-self.key_time))
        elif self.portal_elapsed<half:
            t=ease(self.portal_elapsed/half);old=self.portal_start
            self.pose=replace(old,opacity=old.opacity*(1-t),scale=1-.60*t,effect=t)
        else:
            t=ease((self.portal_elapsed-half)/half)
            self.pose=Pose(dest,'idle',angle,flip=self.direction<0 if self.portal_target is not None else False,
                           opacity=t,scale=.4+.6*t,effect=1-t,
                           profile=self.portal_target is not None,ledge='window' if self.portal_target is not None else '')
        return self.pose
    def _fullscreen_update(self,dt,active):
        if active:
            if not self.fullscreen:
                self._clear_tree();self.fullscreen=True;self.fullscreen_time=0.;self.fullscreen_pose=self.pose;self.desktop_preview_until=-1.
                self._clear_route();self._clear_gestures()
                self.dragged=False;self.keyboard_until=-1;self.reappear_time=None
            self.fullscreen_time+=dt
            t=ease(self.fullscreen_time/.26);old=self.fullscreen_pose
            self.pose=replace(old,opacity=old.opacity*(1-t),scale=1-.65*t,effect=(1-t)*t)
            return self.pose
        if self.fullscreen:
            self.fullscreen=False;self.reappear_time=0.;self.mouse_return_until=self.clock+1.
            self.pose=Pose(self.home(),'idle',opacity=0.,scale=.4)
        if self.reappear_time is not None:
            self.reappear_time+=dt;t=ease(self.reappear_time/.3)
            self.pose=Pose(self.home(),'idle',opacity=t,scale=.4+.6*t,effect=(1-t)*t)
            if t>=1:self.reappear_time=None
            return self.pose
        return None
    def _walk_to(self,q,dt,run=False,arrival_speed=0.):
        p=self.pose.point
        dist=p.distance(q)
        vmax=self.run_speed if run else self.speed
        accel=230 if run else 130
        # Separate sprint and walk animation, with deceleration into arrival.
        limit=max(9,min(vmax,(arrival_speed**2+2*200*dist)**.5))
        target_speed=min(vmax,limit)
        self.velocity+=max(-250*dt,min(accel*dt,target_speed-self.velocity))
        nextp=step_toward(p,q,min(dist,max(0.,self.velocity)*dt))
        dx=q.x-p.x;dy=q.y-p.y
        lean=max(-14,min(14,-atan2(dy,abs(dx)+8)*180/pi))*(1 if dx>=0 else -1) if run else 0.
        a=turn_toward(self.pose.angle,lean,360*dt)
        state='run' if run and self.velocity>self.speed*1.15 else 'walk'
        self.pose=Pose(nextp,state if p.distance(nextp)>.01 else 'idle',a,q.x<p.x)
        if nextp.distance(q)<.01:self.velocity=min(arrival_speed,vmax);return True
        return False
    def _make_path(self,window):
        key=(self.screen,window)
        if key!=self.route_key:
            self.route_key=key
            self.route_cache=visible_exterior(window,self.screen,self.pose.point,self.margin) if window is not None else None
        return self.route_cache
    def face_point(self,p=None):
        p=p or self.pose;a=p.angle*pi/180
        if p.ledge:
            dx=(-35 if p.flip else 35);dy=-15
            return Point(p.point.x+dx*cos(a)+dy*sin(a),p.point.y-dx*sin(a)+dy*cos(a))
        if p.profile and p.heading is not None:
            h=p.heading*pi/180;return Point(p.point.x+41*cos(h),p.point.y+41*sin(h))
        local_y=-55-p.lift*(224/384)
        return Point(p.point.x+local_y*sin(a),p.point.y+local_y*cos(a))
    def _track_pose(self,mouse,dt,state='track',phase=0.,lift=0.):
        """Closed-loop tracking, not a playback of a prerecorded clip.
        Move along the actual edge when attached; otherwise take tiny bounded
        steps near the resting spot. Pointer position drives every tick."""
        p=self.pose.point;a=self.pose.angle if self.attached else 0.
        flip=self.nuzzle_flip if state in ('hunt','affection') else False
        # Gesture recognition keeps raw samples, but locomotion uses a
        # spatially dead-zoned, low-pass cursor. Subpixel sensor noise or
        # rapid alternating samples must not physically pull the idle pet.
        if state!='hunt':mouse=self.motion_cursor if mouse is not None else None
        if mouse is not None and (state=='hunt' or (state in ('track','stroke') and self.motion_cursor_speed>22)):
            if self.attached and self.path is not None:
                # Project motion onto the tangent of the allowed edge only.
                u,_=self.path.at(self.progress-1);v,_=self.path.at(self.progress+1)
                length=u.distance(v)
                if length>0.01:
                    proj=((mouse.x-p.x)*(v.x-u.x)+(mouse.y-p.y)*(v.y-u.y))/length
                    top_speed=(22 if phase<.29 else 110 if phase<.54 else 42) if state=='hunt' else 24 if state in ('peek','affection') else 44
                    deadzone=0 if state=='hunt' else 15 if state=='stroke' else 12 if state=='track' else 5
                    drive=max(0,abs(proj)-deadzone)*(1 if proj>=0 else -1)
                    step=max(-top_speed*dt,min(top_speed*dt,drive*dt*2.2))
                    q=self.progress+step
                    progress=q%self.path.length if self.path.closed else max(0,min(self.path.length,q))
                    candidate,angle=self.path.at(progress)
                    self.progress=progress;p,a=candidate,angle
            elif self.mode not in (Mode.FOCUS,Mode.PAUSE,Mode.FOLLOW):
                home=self.pose.point if self.free_roam else self.home()
                limit=32 if state=='hunt' else 23
                dx=mouse.x-home.x;dy=mouse.y-home.y+55
                dead=0 if state=='hunt' else 13
                dx=max(0,abs(dx)-dead)*(1 if dx>=0 else -1)
                dy=max(0,abs(dy)-dead)*(1 if dy>=0 else -1)
                q=Point(home.x+max(-limit,min(limit,dx*.58)),home.y+max(-12,min(12,dy*.32)))
                q=self.screen.clamp(q)
                speed=(22 if phase<.29 else 145 if phase<.54 else 45) if state=='hunt' else 25 if state=='affection' else 54
                if p.distance(q)>2. or state=='hunt':p=step_toward(p,q,speed*dt)
        self.velocity=0.;self.track_until=self.clock+.30
        # Interaction/portrait sprites have a bottom-up anchor, not the
        # ledge puppet's horizontal body axis. Keep route position but face
        # the user upright. Only the intentional window peek keeps its angle.
        self.pose=Pose(p,state,a if state=='peek' else 0.,flip if state=='peek' else False,phase=phase,lift=lift)
        return self.pose

    def _advance_path(self,d):
        q=self.progress+self.direction*d
        if self.path.closed:
            self.progress=q%self.path.length;return
        if q>=self.path.length or q<=0:
            self.progress=max(0,min(self.path.length,q))
            origin,ang=self.path.at(self.progress)
            old=self.direction
            end_progress=max(0,min(self.path.length,self.progress-old*32.))
            dest,_=self.path.at(end_progress)
            rad=ang*pi/180;T=Point(cos(rad)*old,-sin(rad)*old);N=outward(ang)
            # Turn on a little outward arc while crawling; don't flip at an
            # endpoint or spin the body about its contact point.
            p1=self.screen.clamp(Point(origin.x+T.x*28+N.x*26,origin.y+T.y*28+N.y*26))
            p2=self.screen.clamp(Point(dest.x+T.x*25+N.x*24,dest.y+T.y*25+N.y*24))
            self.turn_curve=CrawlCurve(origin,p1,p2,dest)
            self.turn_s=0.;self.turn_end=end_progress;self.turn_direction=-old
            self.velocity=min(49,max(28,self.velocity));self.pending_reverse=False
        else:self.progress=q

    def _turn_step(self,dt):
        self.turn_s=min(self.turn_curve.length,self.turn_s+max(27,min(49,self.velocity))*dt)
        p=self.turn_curve.at(self.turn_s)
        angle=self.pose.angle
        if self.turn_s>=self.turn_curve.length-.001:
            self.progress=self.turn_end;self.direction=self.turn_direction
            self.turn_curve=None;p,angle=self.path.at(self.progress)
            self.break_at=self.clock+self.rng.uniform(2.8,6.)
        self.pose=Pose(p,'climb',angle,self.direction<0)
        return self.pose
    def _clear_idle_action(self):
        # Explicit activity or mode/position changes cancel the little
        # portrait in place; never leave a frozen action or start a portal.
        if self.pose.state in self.IDLE_ACTIONS:
            self.pose=Pose(self.pose.point,'idle')
        self.idle_action=None;self.idle_action_start=None;self.idle_action_point=None
        self.idle_action_due=None

    def _next_relaxed_action(self,available):
        # Shuffled set without adjacent repeats. Short remaining idle
        # windows may pick a shorter action; unused ones stay queued.
        if not self.idle_actions_bag:
            self.idle_actions_bag=list(self.IDLE_ACTIONS)
            self.idle_rng.shuffle(self.idle_actions_bag)
        for name in self.idle_actions_bag:
            if name!=self.idle_action_last and self.IDLE_ACTIONS[name]+.15<=available:
                self.idle_actions_bag.remove(name)
                return name
        return None

    def _relaxed_idle(self,p,idle_seconds,window,mouse,hover,physical_move):
        """Drive a front-facing in-place pose only when ordinary idle won.
        The core engine always decides activity, routes and demos first.
        Physical idle is authoritative; no synthetic idle is manufactured.
        """
        states=('idle',*self.IDLE_ACTIONS)
        safe=(self.mode in (Mode.AUTO,Mode.FOCUS) and p.state in states and
              not self.dragged and not self.fullscreen and not self.free_roam and
              not self.attached and self.path is None and self.portal_elapsed is None and
              self.approach_phase is None and self.tree_stage is None and
              self.clock>=self.desktop_preview_until and self.real_clock>=self.habitat_preview_until and
              self.clock>=self.interaction_until and self.clock>=self.keyboard_until and
              not self.manual_feed and self.feed_start is None and self.hunt_start is None and
              self.angry_since is None and self.real_clock>=self.anger_cooldown_until and
              not hover and not physical_move and idle_seconds>=.5 and
              (p.point.distance(self.home())<=2. or self.rest_at_drag))
        # The next actual exploration threshold has absolute priority.
        # No window path means the pet may safely relax at its home until
        # desktop exploration at 120s; Focus never auto-explores.
        available=float('inf')
        if self.mode==Mode.AUTO:
            available=120.-idle_seconds
            if window is not None and idle_seconds<self.delay:
                available=min(available,self.delay-idle_seconds)
            elif window is not None and self.route_cache is not None:
                available=0.
        active=self.idle_action
        if active is not None:
            same=p.point.distance(self.idle_action_point)<.01
            elapsed=self.clock-self.idle_action_start
            remaining=self.IDLE_ACTIONS[active]-elapsed
            if safe and same and remaining>0 and remaining+.03<available:
                self.pose=Pose(self.idle_action_point,active,phase=max(0.,min(1.,elapsed/self.IDLE_ACTIONS[active])))
                return self.pose
            if p.state in self.IDLE_ACTIONS:p=Pose(p.point,'idle')
            self.pose=p
            self.idle_action=None;self.idle_action_start=None;self.idle_action_point=None
            self.idle_action_due=self.real_clock+self.idle_rng.uniform(8.,15.) if safe else None
            return p
        if not safe:
            self.idle_action_due=None
            if p.state in self.IDLE_ACTIONS:
                self.pose=Pose(p.point,'idle');return self.pose
            return p
        if self.idle_action_due is None:
            self.idle_action_due=self.real_clock+self.idle_rng.uniform(5.,7.)
        if idle_seconds<5. or self.real_clock<self.idle_action_due:return p
        name=self._next_relaxed_action(available)
        if name is None:return p
        self.idle_action=name;self.idle_action_last=name;self.idle_action_start=self.clock
        self.idle_action_point=p.point
        self.pose=Pose(p.point,name,phase=0.)
        return self.pose

    def update(self,dt,idle_seconds,window=None,mouse=None,hover=False,fullscreen=False):
        # Animation simulation is capped to keep motion stable after a slow frame.
        # Anger safety deadlines must still advance with uncapped monotonic dt.
        self.real_clock+=max(0.,float(dt))
        fs=self._fullscreen_update(max(0,min(float(dt),.25)),fullscreen)
        if fs is not None:
            self.clock+=max(0,min(float(dt),.25));return fs
        if self.tree_stage is not None:
            preview=self.real_clock<self.habitat_preview_until
            moved=(mouse is not None and self.last_cursor is not None and mouse.distance(self.last_cursor)>5.)
            if ((not preview and idle_seconds<self.HABITAT_IDLE)
                    or (moved and self.real_clock>=self.habitat_grace_until)):
                self._clear_tree();self._start_portal()
                self.mouse_return_until=self.clock+.7;self.interaction_until=self.clock+1.5
        old=self.pose
        # Keep physical input (hover/anger/wake) raw, independently of the
        # filtered pointer used for gaze and locomotion. A small stickiness
        # radius holds a completely still target through sampled noise.
        sim_dt=max(0,min(float(dt),.25))
        if mouse is None:
            self.motion_cursor=None;self.motion_cursor_speed=0.
        elif self.motion_cursor is None:
            self.motion_cursor=mouse;self.motion_cursor_speed=0.
        else:
            d=self.motion_cursor.distance(mouse)
            step=max(0.,d-1.75)*(1-2**(-sim_dt/.055))
            self.motion_cursor=step_toward(self.motion_cursor,mouse,step)
            self.motion_cursor_speed+=(step/max(.001,sim_dt)-self.motion_cursor_speed)*(1-2**(-sim_dt/.07))
        # Two idle stages: real window sill, then free desktop exploration.
        free=self.mode in (Mode.AUTO,Mode.ROAM) and (idle_seconds>=120 or self.clock<self.desktop_preview_until or self.tree_stage is not None)
        # Complete the fixed-edge peek before switching idle exploration tiers;
        # otherwise the desktop route could reveal a partially hidden portrait.
        if self.clock<self.mouse_return_until:free=False
        if self.peek_start is not None:free=self.free_roam
        if not self.dragged and self.mode!=Mode.PAUSE and free!=self.free_roam:
            self.free_roam=free
            # Keep an in-progress return-home portal. A window-targeted portal
            # must be cancelled when its destination is no longer on our route.
            returning=self.portal_elapsed is not None and self.portal_target is None
            saved=(self.portal_elapsed,self.portal_start)
            self._clear_route()
            if returning:self.portal_elapsed,self.portal_start=saved
            self.free_since=self.clock if free else None;self.peek_start=None;self.peek_anchor=None
        # Raw input movement is separate from the filtered gaze cursor.
        physical_move=(mouse is not None and self.last_cursor is not None and mouse.distance(self.last_cursor)>2.5)
        p=self._update(dt,idle_seconds,window,mouse,hover)
        p=self._relaxed_idle(p,idle_seconds,window,mouse,hover,physical_move)
        if self.mode==Mode.PAUSE or self.dragged:return p
        if self.portal_elapsed is not None:return p
        # Convert the live pointer to the pet's LOCAL axes, including pet
        # rotation on walls / ceiling. Eyes and head follow in that frame.
        dt=max(0,min(float(dt),.25))
        mouse=self.motion_cursor if mouse is not None else None
        tx=ty=target_reach=0.
        if mouse is not None and mouse.distance(p.point)<200:
            a=p.angle*pi/180;dx=mouse.x-p.point.x;dy=mouse.y-p.point.y
            local_x=cos(a)*dx-sin(a)*dy;local_y=sin(a)*dx+cos(a)*dy
            if p.flip:local_x=-local_x
            face_y=local_y+55+p.lift*(224/384)
            tx=max(-1.,min(1.,(local_x+7)/47))
            ty=max(-1.,min(1.,face_y/42))
            dist=hypot(local_x+7,face_y)
            if p.state in ('track','stroke','idle','peek','affection','hunt','sniff','wave'):
                target_reach=max(0.,min(1.,(100-dist)/70)) if p.state!='peek' else .5*max(0.,min(1.,(80-dist)/55))
        k=1-2**(-dt/.085)
        self.look_x+=(tx-self.look_x)*k
        self.look_y+=(ty-self.look_y)*k
        self.reach+=(target_reach-self.reach)*(1-2**(-dt/.11))
        distance=old.point.distance(p.point)
        if p.state in ('walk','run','dock','climb','track','stroke','hunt','tree_approach','tree_climb') and distance<self.run_speed*dt+5:
            self.gait=(self.gait+distance/(24.+10.*max(0,min(1,self.locomotion-1))))%1.
            self.side_gait=(self.side_gait+distance/(30.+8.*max(0,min(1,self.locomotion-1))))%1.
        # Tail is a separate damped joint; state changes accelerate smoothly
        # instead of changing a global sinusoid's frequency mid-cycle.
        ts=10. if p.state in ('hunt','run') else 6.7 if p.state=='stroke' else 5.5 if self.reach>.25 else 2.8
        if p.state in ('settle','sleep','tree_sleep'):ts=.85
        self.tail_speed+=(ts-self.tail_speed)*(1-2**(-dt/.25))
        self.tail_phase+=self.tail_speed*dt
        wag=sin(self.tail_phase)*((.14 if p.state in ('settle','sleep','tree_sleep') else .28)+.48*self.reach)
        if p.state=='groom':wag+=.42*sin(pi*p.phase)**.6*sin(4*pi*p.phase)
        if self.clock>=self.tail_flick_at:
            self.last_tail_flick=self.clock
            # Independent irregular little distal flicks and curls, not a
            # repeated whole-body movement.
            self.tail_flick_at=self.clock+self.rng.uniform(4.5,10.)
        age=self.clock-self.last_tail_flick
        flick=sin(age*pi/.8)**2*sin(age*2*pi/.8) if 0<=age<.8 else 0.
        target_tip=.24*sin(self.tail_phase*.63-1.2)+.74*flick
        if p.state=='groom':target_tip+=.60*sin(pi*p.phase)**.7*sin(5*pi*p.phase+.5)
        if p.state in ('track','stroke','hunt','affection'):
            target_tip+=.48*self.reach*sin(self.tail_phase*1.7)
        self.tail_tip+=(target_tip-self.tail_tip)*(1-2**(-dt/.07))
        step_intensity=min(1.,distance/max(.001,dt*45)) if p.state in ('track','stroke','walk','run','dock','climb','hunt','tree_approach','tree_climb') and distance<self.run_speed*dt+7 else 0.
        self.stride+=(step_intensity-self.stride)*(1-2**(-dt/.09))
        actual=distance/max(.001,dt)
        motion=min(2.,actual/max(1.,self.speed)) if p.state in ('walk','run','dock','climb','tree_approach','tree_climb') and distance<self.run_speed*dt+5 else 0.
        self.locomotion+=(motion-self.locomotion)*(1-2**(-dt/.085))
        profile=p.state in ('walk','run','align','dock','climb','groom','tree_approach','tree_climb','tree_sleep') or (self.attached and p.state=='idle')
        ledge=('screen' if self.screen_edge else 'window') if self.attached and self.turn_curve is None and p.state in ('walk','idle','feed','groom') else ''
        if ledge and self.path is not None:
            _,raw_angle=self.path.at(self.progress)
            p=replace(p,angle=raw_angle+(180 if ledge=='screen' else 0),
                      flip=(self.direction<0) != (ledge=='screen'))
        moving=profile and distance>.03 and distance<self.run_speed*dt+4
        if moving:
            desired=atan2(p.point.y-old.point.y,p.point.x-old.point.x)*180/pi
            if self.body_heading is None or not old.profile:
                self.body_heading=desired;self.front_heading=desired;self.rear_heading=desired
            else:
                # Head anticipates the change, mid-body follows, rear hips lag
                # by travelled distance instead of rotating the whole bitmap.
                def follow_angle(current,target,half_life):
                    delta=(target-current+180)%360-180
                    return current+delta*(1-2**(-dt/half_life))
                self.front_heading=follow_angle(self.front_heading,desired,.045)
                self.body_heading=follow_angle(self.body_heading,self.front_heading,.135)
                self.rear_heading=follow_angle(self.rear_heading,self.body_heading,.235)
        elif profile and self.body_heading is None:
            self.body_heading=-p.angle+(180 if p.flip else 0)
            self.front_heading=self.body_heading;self.rear_heading=self.body_heading
        elif profile and self.body_heading is not None:
            k=1-2**(-dt/.24)
            self.front_heading+=((self.body_heading-self.front_heading+180)%360-180)*k
            self.rear_heading+=((self.body_heading-self.rear_heading+180)%360-180)*k
        front=0. if self.body_heading is None else max(-37,min(37,1.55*((self.front_heading-self.body_heading+180)%360-180)))
        rear=0. if self.body_heading is None else max(-38,min(38,1.55*((self.rear_heading-self.body_heading+180)%360-180)))
        self.pose=replace(p,look_x=self.look_x,look_y=self.look_y,gait=self.gait,reach=self.reach,tail=wag,stride=self.stride,
                          locomotion=self.locomotion,profile=profile,heading=self.body_heading,front_bend=front,rear_bend=rear,tail_tip=self.tail_tip,ledge=ledge,free_roam=self.free_roam,side_gait=self.side_gait)
        return self.pose

    def preview_desktop(self):
        """Explicit, bounded menu demo. Does not alter physical idle_seconds."""
        if self.fullscreen or self.dragged:return False
        if self.mode not in (Mode.AUTO,Mode.ROAM):self.set_mode(Mode.AUTO)
        self._clear_tree();self._clear_route();self._clear_gestures()
        self.desktop_preview_until=self.clock+30.
        self.free_since=self.clock;self.free_roam=True
        self.keyboard_until=-1.;self.interaction_until=-1.
        return True

    def _clear_tree(self):
        """Remove habitat props immediately on deliberate interaction."""
        if self.tree_stage is not None or self.pose.tree is not None:
            self.pose=Pose(self.pose.point,'idle')
            self.tree_block_until=self.real_clock+2.
        self.tree_stage=None;self.tree_base=None;self.tree_curve=None;self.tree_s=0.;self.tree_sleep_since=None
        self.habitat_preview_until=-1.;self.habitat_grace_until=-1.
    def _start_tree(self):
        self._clear_route();self._clear_gestures()
        self.free_roam=True;self.free_since=self.clock
        # Choose a nearby safe base, then approach it from the left. The whole
        # small scene remains on the active visible display.
        safe=self.screen.inset(120.)
        origin=self.pose.point
        candidates=[safe.clamp(Point(origin.x+dx,origin.y+dy)) for dx,dy in
                    ((135.,45.),(-135.,45.),(100.,-95.),(-100.,-95.))]
        eligible=[q for q in candidates if q.distance(origin)>=90.]
        self.tree_base=self.rng.choice(eligible or candidates)
        # Even on tiny secondary screens the climb controls stay in bounds.
        b=self.tree_base
        stage=self.screen.clamp(Point(b.x-38.,b.y-8.))
        end=self.screen.clamp(Point(b.x,b.y-40.))
        p1=self.screen.clamp(Point(b.x-10.,b.y-8.))
        p2=self.screen.clamp(Point(b.x-12.,b.y-32.))
        self.tree_curve=CrawlCurve(stage,p1,p2,end)
        self.tree_stage='approach';self.tree_s=0.;self.velocity=0.
    def habitat_now(self):
        """Menu preview: a 20-second habitat visit, with physical idle unchanged."""
        if self.fullscreen or self.dragged:return False
        if self.mode not in (Mode.AUTO,Mode.ROAM):self.set_mode(Mode.AUTO)
        self._clear_tree();self._start_tree()
        self.habitat_preview_until=self.real_clock+20.
        self.habitat_grace_until=self.real_clock+1.
        self.desktop_preview_until=-1.;self.keyboard_until=-1.
        self.interaction_until=-1.
        return True
    def _tree_step(self,dt):
        base=self.tree_base;curve=self.tree_curve
        if self.tree_stage=='approach':
            target=curve.at(0.)
            arrived=self._walk_to(target,dt,run=False,arrival_speed=18.)
            close=self.pose.point.distance(base)<=60.
            self.pose=replace(self.pose,state='tree_approach',tree=base if close else None)
            if arrived:self.tree_stage='climb';self.tree_s=0.
            return self.pose
        if self.tree_stage=='climb':
            self.velocity=min(29.,self.velocity+75.*dt)
            self.tree_s=min(curve.length,self.tree_s+self.velocity*dt)
            q=curve.at(self.tree_s)
            self.pose=Pose(q,'tree_climb',tree=base)
            if self.tree_s>=curve.length-.001:
                self.tree_stage='sleep';self.tree_sleep_since=self.clock;self.velocity=0.
            return self.pose
        self.velocity=0.
        if self.tree_sleep_since is None:self.tree_sleep_since=self.clock
        phase=ease(min(1.,max(0.,(self.clock-self.tree_sleep_since)/.6)))
        self.pose=Pose(curve.at(curve.length),'tree_sleep',phase=phase,tree=base)
        return self.pose
    def _valid_peek(self,point,angle,window=None):
        window=self.last_window if window is None else window
        if window is None or self.screen_edge:return False
        # The overlay masks the real rectangle, not an imaginary full-width
        # strip. Reserve the full portrait width (all five skins, plus lean)
        # on both sides so no tail or limb can leak around a narrow window.
        margin=65.
        return (window.h>=100. and abs((angle+180)%360-180)<5.
                and window.x+margin<=point.x<=window.right-margin
                and 20.<=window.y-point.y<=46.
                and self.screen.contains(point))
    def _rebase_peek(self,window):
        """Move the fixed local anchor with an actual moved/resized window.

        Do not follow a different or no-longer-visible top edge. The caller
        cancels/replans invisibly instead of revealing the hidden body.
        """
        old=self.last_window
        if window is None or old is None or self.path is None:return False
        anchor=self.peek_anchor or self.path.at(self.progress)[0]
        wanted=Point(anchor.x+window.x-old.x,anchor.y+window.y-old.y)
        if not self._valid_peek(wanted,0.,window):return False
        route=visible_exterior(window,self.screen,wanted,self.margin)
        if route is None:return False
        # Top segment is exactly linear. Project analytically rather than
        # re-running the sampled nearest search; repeated resize events
        # must not accumulate tiny rounding errors into horizontal drift.
        base=route.base if isinstance(route,EdgeSpan) else route
        top_s=wanted.x-(base.rect.x+base.r)
        if not 0.<=top_s<=base.rect.w-2.*base.r:return False
        progress=(top_s-route.start)%base.length if isinstance(route,EdgeSpan) else top_s
        if isinstance(route,EdgeSpan) and progress>route.length:return False
        point,angle=route.at(progress)
        if point.distance(wanted)>1e-5 or not self._valid_peek(point,angle,window):return False
        self.path=route;self.route_cache=route;self.route_key=(self.screen,window)
        self.progress=progress;self.peek_anchor=point;self.last_window=window
        self.attached=True;self.pose=replace(self.pose,point=point)
        return True
    def _begin_peek(self,point):
        self.groom_start=None;self.peek_start=self.clock;self.peek_anchor=point;self.velocity=0.
        # The existing side rig ducks away at the same contact point.
        self.pose=Pose(point,'idle',0.,self.direction<0,phase=0.)
        return self.pose
    def _peek_pose(self,mouse):
        if self.path is None or not self.attached or self.last_window is None:
            return None
        point,angle=self.path.at(self.progress)
        if self.peek_anchor is None:self.peek_anchor=point
        point=self.peek_anchor
        if not self._valid_peek(point,angle):return None
        t=max(0.,(self.clock-self.peek_start)/3.8)
        self.velocity=0.
        # Every stage uses precisely the same path anchor. Fade the small
        # side-climbing rig out first, then raise ONLY the part of the front
        # portrait above the sill; retract fully before the side rig returns.
        if t>=1.:
            self.peek_start=None;self.peek_anchor=None
            self.next_peek=self.clock+self.rng.uniform(12,20)
            self.pause_until=self.clock+.4
            self.pose=Pose(point,'idle',angle,self.direction<0)
        elif t<.07:
            self.pose=Pose(point,'idle',angle,self.direction<0,opacity=1.-ease(t/.07))
        elif t>=.93:
            self.pose=Pose(point,'idle',angle,self.direction<0,opacity=ease((t-.93)/.07))
        else:
            depth=ease((t-.07)/.17) if t<.24 else (ease((.93-t)/.19) if t>.74 else 1.)
            # Convert the real world-space window top into the 384px texture.
            # A source cutoff at most 122px reveals only the head; a negative
            # cutoff is fully behind the window. Never lift the full body out.
            edge=192.+(self.last_window.y-point.y)*384./224.
            bob=4.*sin(t*6.*pi)
            curiosity=0. if mouse is None else 4.*max(-1.,min(1.,(point.y-mouse.y)/75.))
            visible=max(100.,min(122.,112.+bob+curiosity))
            cutoff=-4.+(visible+4.)*depth
            lift=cutoff-edge
            self.pose=Pose(point,'peek',phase=t,lift=lift)
        return self.pose
    def _cancel_invalid_peek(self,dt):
        # New window geometry no longer covers the hidden portrait. Remove
        # it before the return portal can render a stale unmasked body.
        self.peek_start=None;self.peek_anchor=None;self.next_peek=self.clock+self.rng.uniform(2.5,5.)
        self._clear_route();self.pose=Pose(self.pose.point,'idle',opacity=0.)
        self._start_portal()
        return self._portal(dt)
    def _groom_pose(self):
        if self.groom_start is None:return None
        t=(self.clock-self.groom_start)/self.GROOM_TIME
        if t>=1.:
            self.groom_start=None;self.next_groom=self.clock+self.rng.uniform(7.,13.)
            return None
        self.velocity=0.
        a=self.path.at(self.progress)[1] if self.attached and self.path is not None else self.pose.angle
        self.pose=Pose(self.pose.point,'groom',a,self.direction<0,phase=max(0.,t))
        return self.pose
    def _stationary_roam(self,point,angle=0.):
        if self.next_groom is None:self.next_groom=self.clock+self.rng.uniform(4.,8.)
        if self.clock>=self.next_groom:
            self.groom_start=self.clock
            self.pose=Pose(point,'groom',angle,self.direction<0)
            return self.pose
        self.pose=Pose(point,'idle',angle,self.direction<0)
        return self.pose
    def _desktop_roam(self,dt):
        elapsed=self.clock-(self.free_since if self.free_since is not None else self.clock)
        edge=elapsed%58>=36
        if edge!=self.screen_edge:
            self.screen_edge=edge;self.attached=False;self.path=None;self.free_target=None
            self.velocity=0.;self.turn_curve=None;self.join_curve=None
        safe=self.screen.inset(85)
        if self.screen_edge:
            path=RoundedPath(self.screen.inset(41),radius=40)
            if self.path!=path:
                self.path=path;self.progress=path.nearest(self.pose.point);self.attached=False
            q,a=path.at(self.progress)
            if not self.attached:
                # Preserve momentum into the contact route instead of an
                # abrupt complete stop at the ledge.
                before=self.pose.point
                if self._walk_to(q,dt,run=before.distance(q)>90,arrival_speed=28.):
                    rad=a*pi/180
                    dot=(q.x-before.x)*cos(rad)-(q.y-before.y)*sin(rad)
                    if abs(dot)>.2:self.direction=1 if dot>=0 else -1
                    self.attached=True;self.break_at=self.clock+self.rng.uniform(2.8,6.5)
                    self.pause_until=-1.;self.pose=Pose(q,'walk',a,self.direction<0)
                return self.pose
            if self.clock>=self.break_at and self.clock>=self.pause_until:
                self.pause_until=self.clock+self.rng.uniform(.8,1.8)
                self.break_at=self.pause_until+self.rng.uniform(2.8,6.5)
            if self.clock<self.pause_until:
                self.velocity=max(0.,self.velocity-140.*dt)
                self._advance_path(self.velocity*dt)
                q,a=path.at(self.progress)
                if self.velocity<=.01:return self._stationary_roam(q,a)
                self.pose=Pose(q,'walk',a,self.direction<0);return self.pose
            self.velocity=min(self.speed,self.velocity+90*dt)
            self._advance_path(self.velocity*dt)
            q,a=path.at(self.progress)
            self.pose=Pose(q,'walk',a,self.direction<0)
            return self.pose
        self.attached=False;self.path=None
        if self.clock<self.free_pause:return self._stationary_roam(self.pose.point,self.pose.angle)
        if self.free_target is None:
            self.free_target=Point(self.rng.uniform(safe.x,safe.right),self.rng.uniform(safe.y,safe.bottom))
        if self._walk_to(self.free_target,dt,run=self.pose.point.distance(self.free_target)>180):
            self.free_target=None;self.free_pause=self.clock+self.rng.uniform(.9,2.8);self.velocity=0.
        return self.pose

    def feed_now(self):
        """Explicit preview of species-appropriate feeding, independent of
        whether the random ledge timer has elapsed."""
        if self.fullscreen or self.mode==Mode.PAUSE:return
        self._clear_idle_action()
        self.desktop_preview_until=-1.;self._clear_tree();self._clear_anger();self.feed_start=self.clock;self.manual_feed=True;self.peek_start=None;self.peek_anchor=None;self.nuzzle_start=None;self.hunt_start=None;self.groom_start=None
        self.social_action=None;self.encounter_since=None;self.hover_until=-1
        self.portal_elapsed=None;self.portal_target=None;self.turn_curve=None;self.approach_phase=None;self.approach_points=[]
        self.velocity=0.

    def _hover_return_home(self,mouse,hover,idle_seconds,dt):
        """Actual contact with a roaming pet returns it to its rest point.

        Physical pointer movement is necessary: a parked cursor should not
        repeatedly wake an animal that merely walks underneath it. Follow
        and focus modes retain their own existing interaction behavior.
        """
        if (not hover or mouse is None or self.last_cursor is None or
                self.mode not in (Mode.AUTO,Mode.ROAM) or
                idle_seconds>=.5 or mouse.distance(self.last_cursor)<.35 or
                self.clock<self.interaction_until or self.pose.point.distance(self.home())<=2.):
            return None
        if self.portal_elapsed is not None and self.portal_target is None:return None
        exploring=(self.attached or self.path is not None or self.free_roam or
                   self.approach_phase is not None or self.turn_curve is not None or
                   self.peek_start is not None or self.groom_start is not None or
                   self.tree_stage is not None or
                   self.pose.state in ('walk','run','climb','groom','peek','tree_approach','tree_climb','tree_sleep'))
        if not exploring:return None
        # Stop every old route and interaction timer. Preserve the source
        # pose for the short portal fade, so no unmasked peek or snap occurs.
        self.desktop_preview_until=-1.
        self._clear_tree();self._clear_route();self._clear_gestures()
        self.free_roam=False;self.free_since=None
        self.last_cursor=mouse
        self.mouse_return_until=self.clock+2.;self.interaction_until=self.clock+2.
        self._start_portal()
        return self._portal(dt)
    def _update(self,dt,idle_seconds,window=None,mouse=None,hover=False):
        dt=max(0,min(float(dt),.25));self.clock+=dt
        if self.dragged or self.mode==Mode.PAUSE:return self.pose
        if window!=self.last_window and self.peek_start is not None:
            if not self._rebase_peek(window):
                self.last_window=window
                return self._cancel_invalid_peek(dt)
        if window!=self.last_window and not self.free_roam:
            self.approach_key=None;self.approach_points=[];self.approach_phase=None;self.velocity=0.;self.turn_curve=None;self.join_curve=None
            if self.attached or self.peek_start is not None or self.portal_target is not None:
                self.attached=False;self.path=None;self.portal_elapsed=None;self.portal_target=None
                self.peek_start=None;self.peek_anchor=None;self.feed_start=None;self.nuzzle_start=None;self.hunt_start=None;self.groom_start=None;self.hover_until=-1
            self.last_window=window
        elif self.free_roam:self.last_window=window
        returned=self._hover_return_home(mouse,hover,idle_seconds,dt)
        if returned is not None:return returned
        # A window move may put the old pet position inside the new content.
        # Immediately reattach through the portal rather than letting a hover
        # or walk state move diagonally through those contents.
        if not hover and self.clock>=self.interaction_until and not self.manual_feed and not self.free_roam and window is not None and self.mode in (Mode.ROAM,Mode.AUTO) and (self.mode==Mode.ROAM or idle_seconds>=self.delay) and self.portal_elapsed is None and not self.attached and window.contains(self.pose.point) and self.clock>=self.keyboard_until:
            route=self._make_path(window)
            if route is not None:
                self.path=route;self.progress=route.nearest(self.pose.point)
                dst,ang=route.at(self.progress)
                self._start_portal(dst,ang);return self._portal(dt)
        # During long-idle exploration a motionless pointer is not a new
        # social visit. Otherwise the gecko can spend unlimited time sleeping
        # underneath the parked cursor and never reach the desktop stage.
        if (self.free_roam or (self.mode in (Mode.AUTO,Mode.ROAM) and idle_seconds>=self.delay and self.peek_start is None)) and mouse is not None and ((self.last_cursor is None and not hover) or (self.last_cursor is not None and mouse.distance(self.last_cursor)<.5)):
            self.last_cursor=mouse
            mouse=None;hover=False;self.encounter_since=None;self.social_action=None
            self.hover_until=-1.;self.last_hover=-10.;self.still_cursor_time=0.
        # Genuine alpha contact interrupts an approach/turn before the
        # stationary front-facing pose is selected. Never strand a ledge rig
        # at 90 degrees just because its old route is still active.
        if hover and mouse is not None and (self.approach_phase is not None or self.turn_curve is not None):
            self._clear_route()
        if hover and mouse is not None and self.groom_start is not None:
            self.groom_start=None;self.next_groom=self.clock+self.rng.uniform(6.,12.)
        # Follow mode holds the actual displayed body when approached, rather
        # than continually moving to a target 82px away from a chasing mouse.
        # Native hit-test and anatomical face/centre fallback both participate.
        if self.mode==Mode.FOLLOW and mouse is not None:
            close=hover or mouse.distance(self.face_point())<30 or mouse.distance(self.pose.point)<35
            if close:self.follow_hold_until=self.clock+.55
        # Hover is based on the actual alpha hit-test supplied by the UI.
        moved=0.
        if hover:self.last_hover=self.clock
        near_gesture=self.approach_phase is None and mouse is not None and mouse.distance(self.pose.point)<132 and (hover or self.clock-self.last_hover<.24 or mouse.distance(self.face_point())<48)
        shake_near=False
        if mouse is not None:
            moved=mouse.distance(self.last_cursor) if self.last_cursor else 0
            instant=moved/max(.001,dt)
            self.cursor_speed+=(instant-self.cursor_speed)*(1-2**(-dt/.07))
            self.still_cursor_time=self.still_cursor_time+dt if instant<21 and self.cursor_speed<24 else 0.
            shake_near,reversed_beat=self._record_shake(mouse,moved,dt,near_gesture)
            if self.last_cursor is not None and dt>0:
                delta=Point(mouse.x-self.last_cursor.x,mouse.y-self.last_cursor.y)
                self.shake=max(0.,self.shake-dt*2.8)
                if shake_near and moved>=5. and instant>=140.:
                    self.shake=min(2.5,self.shake+(.85 if reversed_beat else .30))
                elif not shake_near:self.shake=0.
                if moved>2:self.last_delta=delta
            self.last_cursor=mouse
        else:
            self.shake=max(0.,self.shake-dt*2.8)
            self._record_shake(None,0.,dt,False)
        # Each pointer visit is an encounter, not a timer that infinitely
        # replays a lick. Hysteresis keeps an encounter alive when a pose's
        # silhouette changes under a stationary cursor.
        if self.approach_phase is None and (near_gesture or (self.encounter_since is not None and mouse is not None and mouse.distance(self.pose.point)<130)):
            self.encounter_last=self.clock
            if self.encounter_since is None:
                self.encounter_since=self.clock;self.encounter_index+=1
                self.encounter_played=False;self.social_action=None
        elif self.clock-self.encounter_last>.65:
            self.encounter_since=None;self.encounter_played=False;self.social_action=None
            if self.angry_since is None and self.hunt_start is None:self.hunt_streak=0
        encounter=self.approach_phase is None and self.encounter_since is not None and mouse is not None and self.clock-self.encounter_last<.65
        if self.portal_elapsed is not None:return self._portal(dt)
        if self.petted_until>self.clock:
            t=1-(self.petted_until-self.clock)/.65
            self.pose=Pose(self.pose.point,'wave' if self.click_count%2==0 else 'affection',lift=3*sin(pi*t),phase=t)
            return self.pose
        if self.mode!=Mode.PAUSE and self.clock<self.keyboard_until:
            # While typing stops, keep keyboard on desk with both paws down;
            # renderer uses elapsed time since latest tap, not last raised pose.
            self.pose=Pose(self.home(),'keyboard',tap=self.tap_index,phase=max(0,self.clock-self.key_time))
            return self.pose
        if self.manual_feed and self.feed_start is not None:
            t=(self.clock-self.feed_start)/self.FEED_TIME
            if t<1:
                self.pose=Pose(self.pose.point,'feed',self.path.at(self.progress)[1] if self.attached and self.path else 0.,self.direction<0,phase=t)
                return self.pose
            self.manual_feed=False;self.feed_start=None;self.next_feed=self.clock+30.;self.pause_until=self.clock+.5
        elif self.manual_feed:self.manual_feed=False
        if self.tree_stage is None and self.mode in (Mode.AUTO,Mode.ROAM) and idle_seconds>=self.HABITAT_IDLE and self.real_clock>=self.tree_block_until and self.clock>=self.interaction_until:
            self._start_tree()
        if self.tree_stage is not None:return self._tree_step(dt)
        angry=self._angry_pose(mouse,moved)
        if angry is not None:return angry
        refractory=self._anger_refractory(mouse)
        if refractory is not None:return refractory
        encounter=encounter and self.encounter_since is not None
        if self.turn_curve is not None and self.path is not None:
            return self._turn_step(dt)
        if self.peek_start is not None:
            p=self._peek_pose(mouse)
            if p is None:return self._cancel_invalid_peek(dt)
            return p
        # A single short shake still elicits hunting. Persisting for roughly
        # half a second while the hunt is playing interrupts it with anger,
        # rather than waiting through several full animations.
        if shake_near and self.hunt_streak>0 and self._persistent_shake():
            return self._start_anger(mouse,moved)
        if self.hunt_start is not None:
            t=(self.clock-self.hunt_start)/.92
            if t>=1:
                self.hunt_start=None;self.hunt_ready=self.clock+.3;self.shake=0.
                self.hover_until=self.clock+.20
                if self.hunt_streak>=3:
                    return self._start_anger(mouse,moved)
            else:
                return self._track_pose(mouse,dt,'hunt',t)
        if shake_near and self.shake>=1.35 and self.clock>=self.hunt_ready and any(v[4] for v in self.shake_samples):
            self.hunt_start=self.clock;self.hunt_streak+=1;self.shake=0.;self.nuzzle_start=None;self.social_action=None;self.encounter_played=True
            self.nuzzle_angle=self.pose.angle if self.attached else 0
            self.nuzzle_flip=mouse.x<self.pose.point.x-8
            self.feed_start=None;self.velocity=0
            return self._track_pose(mouse,dt,'hunt',0.)
        if self.mode==Mode.FOLLOW and self.clock<self.follow_hold_until:
            # Preserve the current profile/angle/location so a cursor that
            # caught the visible sprite does not lose its hit target to a
            # different front-facing silhouette before the click arrives.
            self.velocity=0.;self.follow_active=False;self.follow_running=False
            if self.pose.ledge or self.pose.angle or (not self.pose.profile and self.pose.flip):
                self.pose=Pose(self.pose.point,'track')
            return self.pose
        if encounter and near_gesture:
            age=self.clock-self.encounter_since
            # Motion interrupts the greeting immediately; the same stationary
            # pointer never retriggers it. After a while, settle and sleep.
            if self.social_action is not None:
                duration=1.10 if self.social_action=='wave' else 1.30
                t=(self.clock-self.social_start)/duration
                if t>=1 or (self.cursor_speed>45 and moved>1.5):
                    self.social_action=None
                else:return self._track_pose(mouse,dt,self.social_action,t)
            if not self.encounter_played and self.still_cursor_time>=.14 and age>=.14:
                self.encounter_played=True
                # Vary greeting by visit, not by a repetition clock. A slow
                # approach may receive a lick; the next visit gets a wave.
                self.social_action='affection' if self.encounter_index%2 else 'wave'
                self.social_start=self.clock
                self.nuzzle_flip=mouse.x<self.pose.point.x-8
                self.feed_start=None
                return self._track_pose(mouse,dt,self.social_action,0.)
            if self.still_cursor_time>7.2:
                return self._track_pose(None,dt,'sleep')
            if self.still_cursor_time>2.2:
                return self._track_pose(None,dt,'settle')
            if age<.16:
                return self._track_pose(mouse,dt,'sniff',age/.16)
            # A gentle stroke over the forehead is a continuous response, not
            # another fixed clip. Slow pointer motion squints the eyes and
            # changes head/paw direction, while a distant approach only looks.
            if hover and 24<self.cursor_speed<90 and mouse.distance(self.face_point())<35:
                return self._track_pose(mouse,dt,'stroke')
            return self._track_pose(mouse,dt)
        if encounter and self.cursor_speed<24:
            # Resting pose can have a smaller hit region; stay peacefully
            # settled even if the pointer is now slightly above the head.
            if self.still_cursor_time>7.2:return self._track_pose(None,dt,'sleep')
            if self.still_cursor_time>2.2:return self._track_pose(None,dt,'settle')
        # Deliberate mouse movement away from the animal is an activity pulse,
        # just like typing: one short portal home instead of a long commute.
        if self.clock>=self.desktop_preview_until and self.clock>=self.interaction_until and self.mode==Mode.AUTO and moved>5 and not near_gesture and not (shake_near and self.shake_samples) and mouse is not None and mouse.distance(self.pose.point)>120 and (self.attached or self.pose.point.distance(self.home())>38):
            self.mouse_return_until=self.clock+.7
            self._start_portal();return self._portal(dt)
        if self.mode==Mode.FOLLOW and mouse is not None and self.clock>=self.interaction_until:
            # Hysteresis: starting and stopping at one single threshold
            # toggles walk/portrait every time the pointer crosses it.
            # Walk towards the inner rest radius and decelerate *before*
            # reaching it. A wider restart radius keeps idle pose still.
            m=self.motion_cursor or mouse
            q=self.screen.inset(60).clamp(Point(m.x,m.y+82))
            p=self.pose.point;dist=p.distance(q)
            if dist>48:self.follow_active=True
            if self.follow_active and dist>26:
                if dist>93:self.follow_running=True
                elif dist<65:self.follow_running=False
                vmax=self.run_speed if self.follow_running else self.speed
                cap=min(vmax,max(0.,(2*220*(dist-26))**.5))
                self.velocity+=max(-250*dt,min(230*dt,cap-self.velocity))
                step=min(max(0.,dist-26),max(0.,self.velocity)*dt)
                nextp=step_toward(p,q,step)
                if step>.01:
                    # Leave subpixel horizontal motion alone when vertical
                    # following, so the lateral facing cannot flip-flop.
                    dx=q.x-p.x
                    flip=self.pose.flip if abs(dx)<5 else dx<0
                    state='run' if self.follow_running and self.velocity>self.speed*1.15 else 'walk'
                    self.pose=Pose(nextp,state,0.,flip)
                    return self.pose
            self.follow_active=False;self.follow_running=False;self.velocity=0.
            self.pose=Pose(p,'track',flip=False);return self.pose
        roam=self.free_roam or self.mode==Mode.ROAM or (self.mode==Mode.AUTO and idle_seconds>=self.delay and self.clock>=self.mouse_return_until)
        near=self.approach_phase is None and mouse is not None and mouse.distance(self.pose.point)<115
        if near and self.mode!=Mode.FOCUS and (self.attached or self.rest_at_drag or roam):
            self.velocity=max(0,self.velocity-170*dt)
            if self.feed_start is None:
                self.pose=Pose(self.pose.point,'track' if self.attached else 'idle')
                self.hover_until=self.clock+.55
                return self.pose
        if self.hover_until>self.clock and self.mode!=Mode.FOCUS:return self.pose
        if self.clock<self.interaction_until:
            # A just-placed or petted pet should remain available rather than
            # immediately starting an approach or returning through a portal.
            self.pose=Pose(self.pose.point,'track' if self.attached else 'idle')
            return self.pose
        # Food has a beginning, a lick/catch beat and a relaxed ending. It only
        # begins while exploring on a horizontal ledge, then resumes that route.
        if self.feed_start is not None:
            t=(self.clock-self.feed_start)/self.FEED_TIME
            if t>=1:
                self.feed_start=None;self.next_feed=self.clock+self.rng.uniform(30,65)
                self.pause_until=self.clock+.5
                self.pose=Pose(self.pose.point,'idle',self.path.at(self.progress)[1] if self.attached and self.path else 0.,self.direction<0)
            else:self.pose=Pose(self.pose.point,'feed',self.path.at(self.progress)[1] if self.attached and self.path else 0.,self.direction<0,phase=t)
            return self.pose
        if not roam:
            self.groom_start=None
            if self.attached and self.mode==Mode.AUTO:
                self.pose=Pose(self.pose.point,'track')
                return self.pose
            self.path=None;self.attached=False
            if self.rest_at_drag and self.mode==Mode.AUTO:return self.pose
            if self.pose.point.distance(self.home())>2:
                if self.pose.point.distance(self.home())<38:self._walk_to(self.home(),dt);return self.pose
                self._start_portal();return self._portal(dt)
            self.pose=Pose(self.home(),'idle')
            return self.pose
        if self.next_peek is None:self.next_peek=self.clock+self.rng.uniform(2.5,5.)
        if self.attached and self.path is not None and not self.screen_edge and self.clock>=self.next_peek:
            point,angle=self.path.at(self.progress)
            # Due peeks remain due until reaching a genuine visible top sill.
            # This is independent of mouse gestures and the previous visual angle.
            if self._valid_peek(point,angle):
                return self._begin_peek(point)
        grooming=self._groom_pose()
        if grooming is not None:return grooming
        if self.next_feed is None:self.next_feed=self.clock+self.rng.uniform(5,9)
        if self.clock>=self.next_feed and (self.attached or self.free_roam):
            self.feed_start=self.clock;self.velocity=0
            self.pose=Pose(self.pose.point,'feed',self.path.at(self.progress)[1] if self.attached and self.path else 0.,self.direction<0)
            return self.pose
        if self.free_roam:return self._desktop_roam(dt)
        self.rest_at_drag=False
        new_path=self._make_path(window)
        if new_path is None:
            self.approach_phase=None;self.approach_points=[];self.attached=False;self.path=None
            if self.pose.point.distance(self.home())>2:self._start_portal();return self._portal(dt)
            self.pose=Pose(self.home(),'idle');return self.pose
        if new_path!=self.path:
            self.path=new_path;self.progress=self.path.nearest(self.pose.point)
            self.attached=False;self.pause_until=-1;self.approach_key=None;self.approach_points=[];self.approach_phase=None
        if not self.attached:
            q,angle=self.path.at(self.progress)
            if self.approach_phase is None:
                plan=docking_plan(self.pose.point,self.path,window,self.screen)
                if plan is None:
                    self._start_portal(q,angle);return self._portal(dt)
                (self.progress,self.dock_target,self.dock_angle,self.dock_stage,route,
                 self.dock_obstacle,self.join_direction,self.join_curve)=plan
                self.approach_key=window;self.approach_points=list(route);self.approach_phase='approach'
                self.join_s=0.;self.velocity=0.
            if self.approach_phase=='approach':
                if self.approach_points:
                    waypoint=self.approach_points[0]
                    if crosses_window(self.pose.point,waypoint,self.dock_obstacle):
                        self._start_portal(self.dock_target,self.dock_angle);return self._portal(dt)
                    remaining=sum(a.distance(b) for a,b in zip([self.pose.point]+self.approach_points,self.approach_points))
                    # A way-point is not a stop sign. Keep momentum into the
                    # next segment and into the tangent-connected curve.
                    carry=43. if len(self.approach_points)<=2 else 30.
                    if not self._walk_to(waypoint,dt,run=remaining>55,arrival_speed=carry):return self.pose
                    self.approach_points.pop(0)
                    if self.approach_points:return self.pose
                self.approach_phase='curve'
                self.velocity=max(38.,min(54.,self.velocity))
            if self.approach_phase=='curve':
                self.velocity+=max(-110*dt,min(110*dt,49.-self.velocity))
                self.join_s=min(self.join_curve.length,self.join_s+self.velocity*dt)
                q=self.join_curve.at(self.join_s)
                self.pose=Pose(q,'climb',self.dock_angle,self.join_direction<0)
                if self.join_s>=self.join_curve.length-.001:
                    self.attached=True;self.approach_phase=None;self.direction=self.join_direction
                    self.break_at=self.clock+self.rng.uniform(2.8,6.5)
                    self.target_speed=self.speed*self.rng.uniform(.68,1.0)
                    self.pose=Pose(self.dock_target,'walk',self.dock_angle,self.direction<0)
                return self.pose
        if self.clock>=self.break_at and self.clock>=self.pause_until:
            self.pause_until=self.clock+self.rng.uniform(.55,1.7)
            self.break_at=self.pause_until+self.rng.uniform(2.1,6.5)
            self.pending_reverse=False
            self.target_speed=self.speed*self.rng.uniform(.65,1.18)
        if self.clock<self.pause_until:
            self.velocity=max(0,self.velocity-150*dt)
            if self.velocity>.01:
                self._advance_path(self.velocity*dt)
                p,a=self.path.at(self.progress)
                a=a
                self.pose=Pose(p,'walk',a,self.direction<0)
            else:
                if self.pending_reverse:
                    self.direction*=-1;self.pending_reverse=False
                p,a=self.path.at(self.progress)
                return self._stationary_roam(p,a)
            return self.pose
        _,ahead=self.path.at(self.progress+self.direction*max(12,self.velocity*.35))
        _,tangent=self.path.at(self.progress)
        turn=abs((ahead-tangent+180)%360-180)
        corner_factor=max(.48,1-turn/100)
        delta=self.target_speed*corner_factor-self.velocity
        self.velocity+=max(-140*dt,min(95*dt,delta))
        self._advance_path(self.velocity*dt)
        p,a=self.path.at(self.progress)
        # Smooth rotation follows the tangent, not abrupt 90-degree flips.
        a=a
        self.pose=Pose(p,'walk',a,self.direction<0)
        return self.pose
