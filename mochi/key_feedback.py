"""Local transient physical key/button feedback for the desktop pet.

The map describes ANSI US *hardware positions*, not typed strings or IME text.
There are no event taps, text events, history, files, network, or system prompts.
"""
from __future__ import annotations
from dataclasses import dataclass
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFont,ImageFilter

# macOS virtual key codes: fixed physical ANSI US positions.
# Position-side selects the pet paw (0 = viewer left, 1 = viewer right).
_LEFT={
    0:'A',1:'S',2:'D',3:'F',5:'G',6:'Z',7:'X',8:'C',9:'V',11:'B',
    12:'Q',13:'W',14:'E',15:'R',17:'T',18:'1',19:'2',20:'3',21:'4',23:'5',
    48:'Tab',49:'Space',50:'`',53:'Esc',55:'Cmd',56:'Shift',57:'Caps',
    58:'Opt',59:'Ctrl',63:'Fn',
    96:'F5',97:'F6',99:'F3',118:'F4',120:'F2',122:'F1',
}
_RIGHT={
    4:'H',16:'Y',22:'6',24:'=',25:'9',26:'7',27:'-',28:'8',29:'0',
    30:']',31:'O',32:'U',33:'[',34:'I',35:'P',36:'Enter',37:'L',38:'J',
    39:"'",40:'K',41:';',42:'\\',43:',',44:'/',45:'N',46:'M',47:'.',
    51:'Backspace',54:'Cmd',60:'Shift',61:'Opt',62:'Ctrl',
    64:'F17',65:'Num .',67:'Num *',69:'Num +',71:'Clear',75:'Num /',
    76:'Num Enter',78:'Num -',79:'F18',80:'F19',81:'Num =',
    82:'Num 0',83:'Num 1',84:'Num 2',85:'Num 3',86:'Num 4',87:'Num 5',
    88:'Num 6',89:'Num 7',91:'Num 8',92:'Num 9',
    98:'F7',100:'F8',101:'F9',103:'F11',105:'F13',106:'F16',
    107:'F14',109:'F10',111:'F12',113:'F15',114:'Help',115:'Home',
    116:'PgUp',117:'Del',119:'End',121:'PgDn',123:'Left',124:'Right',
    125:'Down',126:'Up',
}
# Code 98 is F7; 97 F6. Every rendering label is a predefined keycap.
KEY_LABELS={**_LEFT,**_RIGHT}
KEY_CODES=tuple(sorted(KEY_LABELS))
MODIFIERS=frozenset((54,55,56,57,58,59,60,61,62,63))
MOUSE_LABELS=('LMB','RMB','MMB')


def key_labels(codes):
    """Stable physical ordering, not a history / sequence of pressed keys."""
    return tuple(dict.fromkeys(KEY_LABELS[c] for c in sorted(codes) if c in KEY_LABELS))


def paw_for_codes(codes):
    """0 left, 1 right, 2 both. Modifiers do not steal a letter's paw."""
    codes=frozenset(codes)
    ordinary=codes-MODIFIERS
    codes=ordinary or codes
    left=any(c in _LEFT for c in codes);right=any(c in _RIGHT for c in codes)
    return 2 if left and right else 1 if right else 0


def mouse_labels(mask):
    return tuple(label for n,label in enumerate(MOUSE_LABELS) if int(mask)&(1<<n))


@dataclass
class PhysicalFeedback:
    """At most one current observed set or one <=85ms visual tap sample."""
    active: frozenset=frozenset()
    sample: frozenset=frozenset()
    visible_until: float=0.
    pending: bool=False
    next_repeat_at: float=0.
    last_pulse: float=-1.
    status: str='blocked'
    buttons: tuple=()
    wait_for_release: bool=False

    def clear(self,status='blocked'):
        if status=='secure':self.wait_for_release=True
        self.active=frozenset();self.sample=frozenset();self.visible_until=0.
        self.pending=False;self.next_repeat_at=0.;self.last_pulse=-1.
        self.status=status;self.buttons=()

    def observe(self,keys,now,status='live'):
        if status!='live' or keys is None:
            self.clear(status if status!='live' else 'blocked')
            return
        self.status='live'
        keys=frozenset(c for c in keys if c in KEY_LABELS)
        if self.wait_for_release:
            if keys:
                # A key held while leaving protected input is never revealed
                # merely because the secure-input flag just became false.
                self.clear('secure')
                return
            self.wait_for_release=False
        new=keys-self.active
        if keys!=self.active:
            if keys:
                self.sample=keys
                self.visible_until=now+.085 if new else now
            elif now>=self.visible_until:
                self.sample=frozenset()
            if new:
                self.pending=True
                self.next_repeat_at=now+.38
            elif not keys:
                self.next_repeat_at=0.
            self.active=keys
        if not self.active and now>=self.visible_until:
            self.sample=frozenset()
            self.pending=False

    def displayed_codes(self,now):
        if self.status!='live':return frozenset()
        if self.active:return self.active
        if now<self.visible_until:return self.sample
        self.sample=frozenset();self.pending=False
        return frozenset()

    def displayed(self,now):
        return key_labels(self.displayed_codes(now))

    def pulse(self,now,aggregate_delta=0):
        """An observed press starts typing; held state is rendered continuously.

        Never invent a paw pulse for unobserved aggregate keyboard counts.
        """
        if self.status!='live':return False,None
        codes=self.displayed_codes(now)
        if not codes:return False,None
        fired=self.pending;self.pending=False
        return fired,paw_for_codes(codes)


@dataclass
class MouseMotion:
    """Bounded relative movement of the decorative mouse, never absolute input."""
    x: float=0.
    y: float=0.
    last: tuple | None=None
    anchor: tuple | None=None
    last_motion: float=-10.
    updated: float=0.
    counts: tuple | None=None
    pulse: tuple=()
    pulse_until: float=0.
    held: tuple=()

    def clear(self):
        self.x=self.y=0.;self.last=None;self.anchor=None;self.last_motion=-10.;self.updated=0.
        self.counts=None;self.pulse=();self.pulse_until=0.;self.held=()

    def observe(self,x,y,now,enabled=True):
        import math
        if not enabled:self.clear();return
        if self.last is None:self.last=self.anchor=(x,y);self.updated=now;return
        dx=x-self.last[0];dy=y-self.last[1];self.last=(x,y)
        dt=max(0.,min(.2,now-self.updated));self.updated=now
        decay=math.exp(-dt*9.)
        self.x*=decay;self.y*=decay
        if abs(x-self.anchor[0])+abs(y-self.anchor[1])>=.35:
            self.last_motion=now
            self.anchor=(x,y)
        self.x=max(-9.,min(9.,self.x+dx*.23))
        self.y=max(-6.,min(6.,self.y+dy*.20))

    def observe_buttons(self,mask,counts,now):
        """Poll current state; real L/R down-counter changes catch short taps.
        No other-button counter is interpreted as middle click: only an
        actual pressed mask can establish that identity.
        """
        self.held=mouse_labels(mask)
        prior=self.counts
        self.counts=tuple(counts[:2])
        if prior is not None:
            pressed=tuple(label for label,old,new in zip(('LMB','RMB'),prior,self.counts)
                          if old is not None and new is not None and new>old)
            if pressed:
                self.pulse=pressed;self.pulse_until=now+.085
        return self.displayed_buttons(now)

    def displayed_buttons(self,now):
        if now>=self.pulse_until:self.pulse=()
        return tuple(b for b in MOUSE_LABELS if b in self.held or b in self.pulse)

    def target(self,now,buttons=()):
        if buttons or now-self.last_motion<.55 or abs(self.x)+abs(self.y)>.3:
            return (round(MOUSE_ANCHOR[0]+self.x,1),round(MOUSE_ANCHOR[1]+self.y,1))
        return None


@dataclass
class PawMotion:
    """Current two geometry points only; no key sequence or pressed history."""
    points: tuple | None=None
    updated: float=0.
    skin: str | None=None
    mouse_mix: float=0.

    def clear(self):
        self.points=None;self.updated=0.;self.skin=None;self.mouse_mix=0.

    def seek(self,skin,desired,rest,now,mouse=False):
        import math
        target=tuple(p if p is not None else r for p,r in zip(desired,rest))
        if self.skin!=skin or self.points is None:
            self.skin=skin;self.points=tuple(rest);self.updated=now-.022;self.mouse_mix=0.
        dt=max(0.,min(.15,now-self.updated));self.updated=now
        alpha=1-math.exp(-dt*36.)
        # Transient animation geometry only; ease the mouse grasp mode
        # independently of the actual key/button signals and target coordinates.
        goal=1. if mouse else 0.
        self.mouse_mix+=(goal-self.mouse_mix)*(1-math.exp(-dt*34.))
        if abs(goal-self.mouse_mix)<.018:self.mouse_mix=goal
        points=[]
        for p,q in zip(self.points,target):
            x=p[0]+(q[0]-p[0])*alpha;y=p[1]+(q[1]-p[1])*alpha
            if math.hypot(x-q[0],y-q[1])<.5:points.append(tuple(q))
            else:points.append((x,y))
        self.points=tuple(points)
        return tuple((round(p[0],1),round(p[1],1)) for p in self.points)



class LocalKeyReader:
    """Injectable Quartz state polling. Security checks happen BEFORE reads."""
    def __init__(self,key_state=None,permission=None,secure=None,session_state=None,request=None):
        self.key_state=key_state
        self.session_state=session_state
        self.permission=permission
        self.secure=secure
        self.request=request

    def security_status(self):
        try:
            if self.secure is None:return 'blocked'
            secure=self.secure()
            if secure is None:return 'blocked'
            return 'secure' if secure else 'safe'
        except Exception:return 'blocked'

    def availability_detail(self,physical=True):
        security=self.security_status()
        if security=='secure':return 'secure','secure-active'
        if security!='safe':return 'blocked','secure-unknown'
        if not physical:return 'blocked','disabled'
        if (self.key_state is None and self.session_state is None) or self.permission is None:return 'blocked','api-unavailable'
        try:
            if not self.permission():return 'blocked','permission-missing'
            return 'live','available'
        except Exception:return 'blocked','api-unavailable'

    def availability(self,physical=True):
        return self.availability_detail(physical)[0]

    def _observe(self,query,codes):
        if query is None:return None
        try:return frozenset(c for c in codes if query(c))
        except Exception:return None

    def read(self,physical=True):
        # Unknown Secure Input state is fail-closed for actual key labels.
        status=self.availability(physical)
        if status!='live':return status,None
        try:
            # Check again after polling, avoiding the security transition race.
            # Login-session table can contain key state not reflected in the
            # hardware table on some macOS/keyboard configurations. Prefer
            # actual HID state; fall back to combined session if it is empty
            # or the HID query fails. Never bypass the preflight permission.
            observed=self._observe(self.key_state,KEY_CODES)
            if not observed:
                session=self._observe(self.session_state,KEY_CODES)
                if session is not None:observed=session
            status=self.availability(physical)
            if status!='live':return status,None
            if observed is None:return 'blocked',None
            return 'live',observed
        except Exception:
            return 'blocked',None

    def probe_a(self,physical=True):
        """Explicit A-position check only; return table booleans or failure.

        Caller displays only temporary source availability/detection status,
        never a typed string. Both tables use the same security checks.
        """
        status,reason=self.availability_detail(physical)
        if status!='live':return reason,None,None
        hid=self._observe(self.key_state,(0,))
        session=self._observe(self.session_state,(0,))
        status,reason=self.availability_detail(physical)
        if status!='live':return reason,None,None
        return 'available',None if hid is None else bool(hid),None if session is None else bool(session)

    def request_access(self,allow_app_request=False):
        """Only call from an explicit, app-specific permission UI action."""
        if not allow_app_request:return 'app-required'
        if self.security_status()!='safe':return 'security-blocked'
        if self.request is None:return 'api-unavailable'
        try:
            if self.permission is not None and self.permission():return 'already-granted'
            self.request()
            return 'granted' if self.permission is not None and self.permission() else 'not-granted'
        except Exception:return 'api-unavailable'


def mac_key_reader():
    """Build read-only state APIs and a separate user-invoked app permission request."""
    import ctypes
    import Quartz as Q
    secure=None
    for path in (
        '/System/Library/Frameworks/Carbon.framework/Frameworks/HIToolbox.framework/HIToolbox',
        '/System/Library/Frameworks/Carbon.framework/Carbon',
        '/System/Library/Frameworks/Carbon.framework/Versions/A/Frameworks/HIToolbox.framework/Versions/A/HIToolbox',
        None,
    ):
        try:
            lib=ctypes.CDLL(path)
            func=lib.IsSecureEventInputEnabled
            func.argtypes=[];func.restype=ctypes.c_bool
            secure=func
            break
        except (OSError,AttributeError):pass
    state=getattr(Q,'CGEventSourceKeyState',None)
    preflight=getattr(Q,'CGPreflightListenEventAccess',None)
    request=getattr(Q,'CGRequestListenEventAccess',None)
    # Older PyObjC wheels can omit bindings even when macOS exports the
    # read-only C APIs. Fallback retains permission preflight and secure gate.
    if state is None or preflight is None or request is None:
        try:
            cg=ctypes.CDLL('/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics')
            if state is None:
                state=cg.CGEventSourceKeyState
                state.argtypes=[ctypes.c_int32,ctypes.c_uint16];state.restype=ctypes.c_bool
            if preflight is None:
                preflight=cg.CGPreflightListenEventAccess
                preflight.argtypes=[];preflight.restype=ctypes.c_bool
            if request is None:
                request=cg.CGRequestListenEventAccess
                request.argtypes=[];request.restype=ctypes.c_bool
        except (OSError,AttributeError):pass
    query=(lambda code:bool(state(getattr(Q,'kCGEventSourceStateHIDSystemState',1),code))) if state else None
    session=(lambda code:bool(state(getattr(Q,'kCGEventSourceStateCombinedSessionState',0),code))) if state else None
    return LocalKeyReader(query,preflight,secure,session,request)


# A fixed ANSI board, with a separate coordinate for every main physical key.
# Width values are ordinary key units, not labels chosen from input text.
BOARD_ROWS=(
    ((53,1),(122,1),(120,1),(99,1),(118,1),(96,1),(97,1),(98,1),(100,1),(101,1),(109,1),(103,1),(111,1),(117,1)),
    ((50,1),(18,1),(19,1),(20,1),(21,1),(23,1),(22,1),(26,1),(28,1),(25,1),(29,1),(27,1),(24,1),(51,1.8)),
    ((48,1.45),(12,1),(13,1),(14,1),(15,1),(17,1),(16,1),(32,1),(34,1),(31,1),(35,1),(33,1),(30,1),(42,1.4)),
    ((57,1.7),(0,1),(1,1),(2,1),(3,1),(5,1),(4,1),(38,1),(40,1),(37,1),(41,1),(39,1),(36,2.1)),
    ((56,2.0),(6,1),(7,1),(8,1),(9,1),(11,1),(45,1),(46,1),(43,1),(47,1),(44,1),(60,1.8),(126,1)),
    ((63,1),(59,1.05),(58,1.05),(55,1.25),(49,4.65),(54,1.25),(61,1.05),(62,1.05),(123,1),(125,1),(124,1)),
)
BOARD_KEY_CODES=frozenset(code for row in BOARD_ROWS for code,_ in row)
# Static legend abbreviation; labels retain the exact Enter, A, etc.
_CAP_TEXT={51:'Bksp',117:'Del',57:'Caps',56:'Shift',60:'Shift',
           55:'Cmd',54:'Cmd',58:'Opt',61:'Opt',59:'Ctrl',62:'Ctrl',
           49:'Space',123:'<',124:'>',125:'v',126:'^'}
_PALETTES={
    'leopard':((173,187,154),(123,148,113),(240,242,222)),
    'crested':((150,165,115),(99,124,80),(246,230,201)),
    'fat_tail':((179,188,153),(129,148,110),(248,232,202)),
    'gargoyle':((142,155,111),(94,116,79),(239,222,194)),
    'giant':((147,160,104),(94,116,67),(237,221,183)),
}

# The authored paws are kept in their original pixels. Only the top rim of
# the replacement board can overlap their lower outlines.
_PAW_POLYS={
 'leopard':(((129,157),(163,157),(165,170),(161,177),(134,178),(128,171)),
            ((193,157),(229,157),(231,170),(226,178),(199,178),(193,170))),
 'crested':(((137,158),(170,158),(174,175),(169,182),(142,182),(136,175)),
            ((185,158),(222,158),(225,176),(219,182),(192,182),(185,175))),
 'fat_tail':(((129,158),(166,158),(169,171),(161,178),(133,178),(128,171)),
             ((193,158),(230,158),(231,173),(225,180),(199,179),(193,172))),
 'gargoyle':(((135,157),(171,157),(174,171),(169,179),(140,179),(134,171)),
             ((185,157),(222,157),(226,171),(220,180),(190,180),(185,171))),
 'giant':(((135,155),(171,155),(174,170),(168,178),(139,178),(134,169)),
          ((185,155),(222,155),(226,171),(220,179),(190,179),(184,169))),
}
_REAR_FEET=(((104,156),(130,157),(132,177),(126,184),(104,183),(102,172)),
            ((228,157),(258,156),(264,171),(257,184),(233,184),(228,177)))

SS=3
CANVAS=384
BOARD_TOP=169
BOARD_BOTTOM=219
Y0=173
ROW_H=4.5
MOUSE_ANCHOR=(251.,165.)

@lru_cache(maxsize=1)
def keycap_boxes():
    """Physical keyboard faces the seated gecko, not the observer.
    Rotate row order and key order by 180 degrees, then apply the existing
    viewer perspective. The space bar is at the pet side (back rim)."""
    result={}
    for i,row in enumerate(reversed(BOARD_ROWS)):
        width=108+i*2.0
        x=181-width/2
        unit=width/sum(w for _,w in row)
        y=Y0+i*ROW_H
        for code,w in reversed(row):
            result[code]=(x+1.1,y+.55,x+unit*w-1.1,y+ROW_H-.5)
            x+=unit*w
    return result


@lru_cache(maxsize=20)
def _font(size):
    # Scalable packaged Pillow font; no external platform dependency.
    try:return ImageFont.load_default(size=size*SS)
    except TypeError:return ImageFont.load_default()

def _box(b):
    l,t,r,bottom=b
    return (round(l*SS),round((t-BOARD_TOP)*SS),round(r*SS),round((bottom-BOARD_TOP)*SS))
def _poly(points,offset=BOARD_TOP):
    return [(round(x*SS),round((y-offset)*SS)) for x,y in points]

def _new_board_layer():
    return Image.new('RGBA',(CANVAS*SS,(BOARD_BOTTOM-BOARD_TOP)*SS))

def _reduce_board(layer):
    return layer.resize((CANVAS,BOARD_BOTTOM-BOARD_TOP),Image.Resampling.LANCZOS)


def _text(d,b,s,size,fill,rotate=False):
    l,t,r,bottom=b
    # Keep long legends inside their actual cap, never float over another key.
    while size>4:
        f=_font(size);tb=d.textbbox((0,0),s,font=f)
        if tb[2]-tb[0] <= (r-l-1)*SS and tb[3]-tb[1]<=(bottom-t+.1)*SS:break
        size-=1
    f=_font(size);tb=d.textbbox((0,0),s,font=f)
    tw=tb[2]-tb[0];th=tb[3]-tb[1]
    x=round((l+r)*SS/2-tw/2);y=round((t+bottom-2*BOARD_TOP)*SS/2-th/2)
    if rotate:
        letters=Image.new('L',(max(1,tw),max(1,th)))
        ImageDraw.Draw(letters).text((-tb[0],-tb[1]),s,font=f,fill=255)
        d.bitmap((x,y),letters.transpose(Image.Transpose.ROTATE_180),fill=fill)
    else:d.text((x-tb[0],y-tb[1]),s,font=f,fill=fill)

def _cap(d,code,b,skin,pressed=False):
    _,edge,key=_PALETTES.get(skin,_PALETTES['leopard'])
    l,t,r,bottom=b
    # A physically depressed cap sits lower, with a darker rim and a lit face.
    top=t+.5 if pressed else t
    bot=bottom-.05 if pressed else bottom-.75
    shadow=(156,78,31,255) if pressed else tuple(max(0,c-25) for c in key)+(255,)
    face=(238,135,48,255) if pressed else key+(255,)
    d.rounded_rectangle(_box((l,t+1,r,bottom+.15)),radius=round(1*SS),fill=shadow)
    d.rounded_rectangle(_box((l,top,r,bot)),radius=round(.9*SS),fill=face,
        outline=(255,219,159,255) if pressed else (247,244,222,180),width=max(1,round(.55*SS)))
    # A shallow front-facing cap's lit front edge remains visible directly
    # below the toe; highlight stays attached to this exact physical cap.
    if pressed:
        d.line(_poly(((l+.3,bottom+.35),(r-.3,bottom+.35))),
               fill=(255,174,57,255),width=round(1.1*SS))
    label=_CAP_TEXT.get(code,KEY_LABELS.get(code,''))
    # An orange backlit keycap reveals its own key identity (not typed text).
    # Printed key legends face the pet. A pressed-cap label is an
    # observer-readable UI overlay, not the printed legend orientation.
    if pressed or code!=49:
        _text(d,(l,top,r,bot),label,10 if pressed else 5,
              (255,255,250,255) if pressed else (90,100,76,220),rotate=not pressed)

def _mouse(d,skin,buttons=(),target=None):
    board,edge,key=_PALETTES.get(skin,_PALETTES['leopard'])
    mx,my=target or MOUSE_ANCHOR
    x,y=mx-9.,my-7.
    # Mouse uses the same low front-facing perspective as the tiny desk
    # keyboard. Buttons face out, their contacts are at y+18.
    d.rounded_rectangle(_box((x,y,x+18,y+27)),radius=round(7.5*SS),fill=edge+(255,))
    d.rounded_rectangle(_box((x+.7,y+.7,x+17.3,y+25.3)),radius=round(6.5*SS),fill=board+(255,))
    d.arc(_box((x+3,y+2,x+15,y+14)),188,345,fill=(216,222,199,185),width=round(.8*SS))
    for name,left,right in (('LMB',x+1.5,x+8.4),('RMB',x+9.6,x+16.5)):
        active=name in buttons
        d.rounded_rectangle(_box((left,y+15,right,y+24)),radius=round(1.6*SS),
                            fill=(238,135,48,255) if active else key+(255,))
        if active:_text(d,(left,y+15,right,y+24),name[0],8,(255,255,255,255))
    d.rounded_rectangle(_box((x+7.5,y+15.5,x+10.5,y+22)),radius=round(1.3*SS),
                        fill=(238,135,48,255) if 'MMB' in buttons else edge+(255,))

@lru_cache(maxsize=8)
def neutral_board(skin):
    """Cache only public, static keyboard art. No input composition here."""
    board,edge,_=_PALETTES.get(skin,_PALETTES['leopard'])
    layer=_new_board_layer()
    d=ImageDraw.Draw(layer,'RGBA')
    # Soft perspective: the top rim fits under the original paws. The
    # expanded front rows are legible at desktop scale.
    d.polygon(_poly(((124,170),(238,170),(244,201),(241,206),(121,206),(118,201))),fill=tuple(max(0,c-42) for c in edge)+(255,))
    d.polygon(_poly(((124,170),(238,170),(243,200.5),(119,200.5))),fill=tuple(round(c*.53+24) for c in board)+(255,))
    d.line(_poly(((124,170),(238,170),(243,200.5))),fill=(210,216,191,210),width=round(1.3*SS))
    d.line(_poly(((119,200.5),(243,200.5))),fill=(107,130,92,255),width=round(1.4*SS))
    for code,b in keycap_boxes().items():_cap(d,code,b,skin)
    return _reduce_board(layer)

def _pressed_layer(skin,codes,buttons,demo=False,mouse_target=None,show_mouse=True):
    # This current-frame layer is never placed in a cache.
    layer=_new_board_layer()
    d=ImageDraw.Draw(layer,'RGBA')
    boxes=keycap_boxes()
    for code in sorted(codes):
        if code in boxes:_cap(d,code,boxes[code],skin,True)
    if show_mouse:_mouse(d,skin,buttons,mouse_target)
    # Compact boards have no numeric keypad or extended navigation strip.
    # A labelled AUX rail key reports those physical inputs without implying
    # an invented position among the main ANSI keys.
    aux=tuple(KEY_LABELS[c] for c in sorted(codes) if c in KEY_LABELS and c not in boxes)
    if aux:
        text='AUX '+aux[0]+(' +'+str(len(aux)-1) if len(aux)>1 else '')
        d.rounded_rectangle(_box((123,201.5,169,206)),radius=round(2*SS),fill=(238,135,48,255))
        _text(d,(123,201.5,169,206),text,9,(255,255,255,255))
    if demo:
        d.rounded_rectangle(_box((213,201.5,240,206)),radius=round(2*SS),fill=(60,80,125,255))
        _text(d,(213,201.5,240,206),'DEMO',8,(255,255,255,255))
    return _reduce_board(layer)


@lru_cache(maxsize=192)
def _paw_mask_cached(skin,quantized_amount,tap):
    amount=quantized_amount/32.
    m=Image.new('L',(CANVAS*SS,CANVAS*SS))
    d=ImageDraw.Draw(m)
    for poly in _REAR_FEET:d.polygon(_poly(poly,offset=0),fill=255)
    for side,poly in enumerate(_PAW_POLYS.get(skin,_PAW_POLYS['leopard'])):
        # A raised paw is above the new board and needs no top-rim mask.
        alpha=round(255*(1-amount)) if tap in (side,2) else 255
        d.polygon(_poly(poly,offset=0),fill=max(0,min(255,alpha)))
    return m.resize((CANVAS,CANVAS),Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(.45))

def _paw_mask(skin,amount,tap):
    return _paw_mask_cached(skin,max(0,min(32,round(amount*32))),tap)


def keyboard_body_only(image,skin,*,amount=0.,tap=0):
    """Interactive alpha cutout of the animal; no keyboard or mouse rectangle."""
    from PIL import ImageChops
    upper=Image.new('L',image.size)
    ImageDraw.Draw(upper).rectangle((0,0,image.width-1,164),fill=255)
    mask=ImageChops.lighter(upper,_paw_mask(skin,amount,tap))
    out=image.copy()
    out.putalpha(ImageChops.multiply(image.getchannel('A'),mask))
    return out


def keyboard_board(skin,codes=(),buttons=(),demo=False,mouse_target=None):
    out=Image.new('RGBA',(CANVAS,CANVAS))
    out.alpha_composite(neutral_board(skin),(0,BOARD_TOP))
    out.alpha_composite(_pressed_layer(skin,codes,buttons,demo,mouse_target),(0,BOARD_TOP))
    return out

def attach_keyboard(image,skin,*,amount=0.,tap=0,codes=(),buttons=(),demo=False,mouse_target=None):
    """Replace the old little generic keyboard beneath existing original paws.

    The character artwork above the board is untouched. The same board
    geometry is used for neutral, held and demo poses; no position hopping.
    """
    out=image.copy()
    out.alpha_composite(neutral_board(skin),(0,BOARD_TOP))
    out.alpha_composite(_pressed_layer(skin,codes,buttons,demo,mouse_target),(0,BOARD_TOP))
    # Bring the authored paws and back feet back over the keyboard rim.
    from PIL import ImageChops
    # Restore paws only inside the new board's coverage. Re-compositing
    # the original antialiased fur above the board would subtly darken it.
    coverage=Image.new('L',image.size)
    coverage.paste(neutral_board(skin).getchannel('A'),(0,BOARD_TOP))
    mask=ImageChops.multiply(_paw_mask(skin,amount,tap),coverage)
    source=image.copy()
    source.putalpha(ImageChops.multiply(source.getchannel('A'),mask))
    out.alpha_composite(source)
    return out


def draw_feedback(image,labels=(),buttons=(),opacity=1.,*,skin='leopard',codes=None,demo=False):
    """Compatibility helper for a neutral untransformed keyboard image.

    Native rendering supplies real physical codes to compose_pose, so left
    and right modifier locations never collapse to a single label.
    """
    if codes is None:
        codes=tuple(next((c for c,label in KEY_LABELS.items() if label==name),-1) for name in labels)
    if not codes and not buttons and not demo:return image
    if opacity<=.08:return image
    overlay=_pressed_layer(skin,codes,buttons,demo,show_mouse=bool(buttons))
    if opacity<1:overlay.putalpha(overlay.getchannel('A').point(lambda a:round(a*opacity)))
    out=image.copy();out.alpha_composite(overlay,(0,BOARD_TOP))
    return out


DEMO_DURATION=7.0
def demo_sample(seconds):
    """Fixed public examples, never read the keyboard in this mode."""
    if seconds<.30:return frozenset(),()
    if seconds<1.70:return frozenset((0,)),()
    if seconds<3.25:return frozenset((36,)),()
    if seconds<4.85:return frozenset((56,0,36)),()
    if seconds<6.40:return frozenset((13,2)),('LMB',)
    return frozenset(),()
