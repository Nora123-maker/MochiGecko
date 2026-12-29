"""Ephemeral local lift dynamics. No event history, global capture or key data."""
from __future__ import annotations
from dataclasses import dataclass
from math import exp, hypot, sin, pi
from .engine import Point

def clamp(x, lo=-1., hi=1.): return max(lo,min(hi,x))

@dataclass
class LiftGesture:
    started: float | None = None
    last: Point | None = None
    last_motion: float = 0.
    updated: float = 0.
    drive: float = 0.
    vertical_drive: float = 0.
    energy: float = 0.
    sway: float = 0.
    velocity: float = 0.
    bounce: float = 0.
    vertical_velocity: float = 0.
    tail: float = 0.
    effort: float = 0.
    wiggle_phase: float = 0.
    direction: Point | None = None
    reversal_at: float = 0.
    reversals: int = 0
    travel: float = 0.
    shaken: bool = False
    dizzy_started: float | None = None
    dizzy_at: float | None = None
    settle_at: float | None = None
    settle_values: tuple = ()
    settle_offset: Point | None = None

    def reset(self):
        self.__dict__.update(LiftGesture().__dict__)

    def engage(self,pointer,now):
        self.reset()
        self.started=now;self.last=pointer;self.updated=self.last_motion=now

    def move(self,pointer,now):
        if self.started is None:self.engage(pointer,now);return
        if self.last is None:return
        dx,dy=pointer.x-self.last.x,pointer.y-self.last.y
        distance=hypot(dx,dy)
        if distance<1.5:return
        dt=max(.012,now-self.last_motion)
        self.last=pointer;self.last_motion=now
        # Movement drives a small gravity-like swing around the fixed grip.
        # A faster move to the right pulls the body left, and vice versa;
        # vertical movement gives the limbs and body independent lag.
        speed=distance/dt
        self.drive=clamp(-dx/dt/520.)
        self.vertical_drive=clamp(-dy/dt/520.)
        self.energy=clamp(speed/700.,0.,1.)
        # A real shake needs multiple energetic, opposed strokes. A single
        # long movement, normal jitter or slow reposition never qualifies.
        self.travel+=distance
        if speed<340. or distance<10.:
            if now-self.reversal_at>.45:self.reversals=0;self.travel=0.
            return
        unit=Point(dx/distance,dy/distance)
        if now-self.reversal_at>.45:self.reversals=0;self.travel=distance;self.direction=None
        if self.direction is None or unit.x*self.direction.x+unit.y*self.direction.y<-.55:
            if self.direction is not None and self.travel>=16.:
                self.reversals+=1
                if self.reversals>=3 and now-self.started>=.13:
                    self.shaken=True
                    if self.dizzy_started is None:self.dizzy_started=now
            self.direction=unit;self.reversal_at=now;self.travel=0.

    def sample(self,now):
        if self.started is None:return 0.,0.,0.,0.,0.,0.,0.
        dt=clamp(now-self.updated,0.,.10);self.updated=now
        age=max(0.,now-self.started)
        quiet=max(0.,now-self.last_motion)
        target=self.drive*exp(-quiet*7.)
        vertical_target=self.vertical_drive*exp(-quiet*8.)
        # A stationary held pet periodically wriggles its feet; this is a
        # short, bounded movement cue, not a continuous stretched shape.
        # Delay the first wriggle until the grip has actually settled.
        beat=(quiet-.65)%2.8
        stationary=(.55*sin(pi*beat/.8)**2 if quiet>=.65 and beat<.8 else 0.)
        wanted=clamp(.09+.88*self.energy*exp(-quiet*5.)+stationary,0.,1.)
        if self.shaken:wanted=max(wanted,.7*exp(-quiet*2.))
        # Underdamped, bounded spring: small overshoot and a natural return
        # after release of pointer acceleration. Tail has its own lag.
        while dt>0:
            h=min(dt,.012)
            self.velocity+=((target-self.sway)*135.-self.velocity*11.)*h
            self.sway=clamp(self.sway+self.velocity*h)
            self.vertical_velocity+=((vertical_target-self.bounce)*115.-self.vertical_velocity*12.)*h
            self.bounce=clamp(self.bounce+self.vertical_velocity*h)
            self.tail+=(self.sway-self.tail)*(1-exp(-h*5.))
            self.effort+=(wanted-self.effort)*(1-exp(-h*10.))
            self.wiggle_phase=(self.wiggle_phase+h*(.7+2.4*self.effort))%1.
            dt-=h
        lift=1-exp(-age*18.)
        blink=max(0.,1-abs((age%3.1)-2.4)/.09)
        return lift,self.sway,self.tail,self.wiggle_phase,blink,self.effort,self.bounce

    def release(self,now,*,cancel=False,offset=None):
        dizzy=self.shaken and not cancel
        dizzy_started=self.dizzy_started
        started=self.started is not None
        values=self.sample(now)
        self.reset()
        if started and not cancel:
            self.settle_at=now;self.settle_values=values
            self.settle_offset=offset
        if dizzy:
            self.dizzy_started=dizzy_started if dizzy_started is not None else now
            self.dizzy_at=now+(.16 if started else 0.)

    def settle_sample(self,now):
        if self.settle_at is None:return None
        phase=(now-self.settle_at)/.16
        if phase<0 or phase>=1.:
            self.settle_at=None;self.settle_values=();self.settle_offset=None
            return None
        factor=1-phase*phase*(3-2*phase)
        lift,sway,tail,wiggle,blink,effort,bounce=self.settle_values
        offset=self.settle_offset or Point(0,0)
        return (lift*factor,sway*factor,tail*factor,wiggle,blink*factor,
                effort*factor,bounce*factor),Point(offset.x*factor,offset.y*factor)

    def dizzy_phase(self,now,duration=1.65):
        if self.dizzy_at is None:return None
        age=now-self.dizzy_at
        if age<0:return None
        if age>=duration:self.dizzy_at=None;return None
        return age/duration

    def dizzy_visual(self,now,duration=1.65):
        """Continuous eye/orbit clock and strength across held + settle.

        The first genuine multi-reversal shake latches dizziness while
        suspended. The recovery timer starts only after setting down.
        """
        start=self.dizzy_started
        if start is None or (not self.shaken and self.dizzy_at is None):return None
        age=max(0.,now-start)
        strength=.5+.5*clamp(age/.10,0.,1.)
        if self.dizzy_at is not None:
            p=max(0.,(now-self.dizzy_at)/duration)
            if p>=1.:return None
            fade=clamp((p-.69)/.31,0.,1.)
            strength*=1.-fade*fade*(3.-2.*fade)
        return age/duration,strength
