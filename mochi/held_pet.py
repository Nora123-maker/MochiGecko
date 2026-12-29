"""Texture-locked original face with a fully articulated suspended-body rig.

A new authored body-only atlas supplies the short upper/lower fore- and hind
limbs. The tail is the original separate puppet tail, never a detached cutout
of the sitting silhouette. Every part shares the same moving neck/hip sockets.
"""
from functools import lru_cache
from math import sin,cos,pi,atan2,hypot
from pathlib import Path
from PIL import Image,ImageDraw,ImageChops,ImageFilter,ImageOps
from .rig import SIZE,clamp,smooth,eye_patch,eyeballs,head_layer,isolated_tail,tail_layer,polygon_mask
from .proportions import compact_head,contour,HEAD_SCALE,scaled_point
from .expression import mouth_bow
from .puppet import put,bone,part as puppet_part

ASSETS=Path(__file__).parent/'assets'
ANCHORS={'leopard':(174,102),'crested':(176,94),'fat_tail':(171,104),'gargoyle':(177,88),'giant':(184,90)}
def held_anchor(skin):return ANCHORS[skin]

@lru_cache(maxsize=5)
def _neutral(skin):
    from .sprites import sprite
    return compact_head(sprite(skin,'idle',0),skin)

@lru_cache(maxsize=50)
def held_part(skin,name,left=False):
    im=Image.open(ASSETS/skin/'held'/(name+'.png')).convert('RGBA')
    return ImageOps.mirror(im) if left else im

@lru_cache(maxsize=5)
def full_tail(skin):
    return ImageOps.mirror(puppet_part(skin,'tail'))

@lru_cache(maxsize=5)
def head_mask(skin):
    pivot,poly=contour(skin);_,neck=pivot
    broad=polygon_mask(poly).filter(ImageFilter.MaxFilter(11))
    outline=tuple(tuple(round(v) for v in scaled_point(q,pivot,HEAD_SCALE[skin])) for q in poly)
    jaw=polygon_mask(outline).filter(ImageFilter.MaxFilter(3))
    # The compacted jaw narrows toward the neck; the lower unscaled mask
    # would collect little seated shoulder or curled-tail scraps. Only the
    # real original cheek fringe uses the broad upper silhouette.
    blend=Image.new('L',(SIZE,SIZE))
    d=ImageDraw.Draw(blend)
    for y in range(SIZE):
        d.line((0,y,SIZE,y),fill=round(255*smooth((y-neck+33)/20)))
    m=Image.composite(jaw,broad,blend)
    # Rounded lower jaw silhouette traced from each compact neutral head.
    # Crop camera-facing chin only, discarding the darker shoulder triangles
    # that can sit immediately under the jaw at the two sides.
    cx=pivot[0]
    offset,curve={'leopard':(1.,.0046),'crested':(2.5,.0050),
                  'fat_tail':(3.8,.0034),'gargoyle':(1.3,.0058),
                  'giant':(2.8,.0053)}[skin]
    ramp=Image.new('L',(SIZE,SIZE),255);rp=ramp.load()
    for x in range(SIZE):
        edge=neck+offset-curve*(x-cx)**2
        start=max(0,min(SIZE,round(edge-1)))
        for y in range(start,SIZE):
            rp[x,y]=round(255*clamp((edge+1.-y)/2.))
    return ImageChops.multiply(m,ramp)

@lru_cache(maxsize=96)
def _head(skin,blink,sway,effort,phase,dizziness=None):
    from .sprites import sprite
    base=sprite(skin,'idle',0)
    # A quick effort-associated squint, not a generic blinking morph. The
    # authored eyes already carry species-specific slit pupils.
    surprise=.24*effort*max(0.,sin(2*pi*phase+.6))**4
    if dizziness is not None:
        # Use the original open iris artwork rather than blinking through
        # the spiral while still suspended.
        cycle,strength=dizziness
        base=spiral_eye(base,skin,cycle,strength)
    elif max(blink,surprise)>.07:
        base=eye_patch(base,sprite(skin,'idle',3),skin,'idle',max(blink,surprise))
    else:base=eyeballs(base,skin,'idle',.46*sway,-.40-.22*effort)
    base=mouth_bow(base,skin,1.4*effort*sin(2*pi*phase+.4)-.7)
    _,cut,_,_=isolated_tail(base,skin,'idle')
    base=base.copy();base.putalpha(ImageChops.multiply(base.getchannel('A'),ImageChops.invert(cut)))
    base=compact_head(base,skin)
    base.putalpha(ImageChops.multiply(base.getchannel('A'),head_mask(skin)))
    return base

def _step(p,angle,length):
    return (p[0]+sin(angle)*length,p[1]+cos(angle)*length)

def _limb(canvas,skin,kind,left,root,upper_angle,lower_angle):
    """Two rigid overlapping original felt bones, with independent bend."""
    upper=held_part(skin,kind+'_upper',left);lower=held_part(skin,kind+'_lower',left)
    # Source tiles point downward and curve slightly to the right. Mirroring
    # flips both coordinates for the opposing limb.
    a=(.45,.19);b=(.65,.81);c=(.43,.18);d=(.59,.72)
    if left:a=(1-a[0],a[1]);b=(1-b[0],b[1]);c=(1-c[0],c[1]);d=(1-d[0],d[1])
    L1,L2=(17.,15.) if kind=='front' else (17.5,15.)
    if skin=='giant':L1+=1;L2+=1
    elbow=_step(root,upper_angle,L1);foot=_step(elbow,lower_angle,L2)
    # Draw lower first; proximal bone overlaps round joint. Both bones have
    # roughly their original scale; no rubber stretching.
    bone(canvas,lower,c,d,elbow,foot)
    bone(canvas,upper,a,b,root,elbow)
    return elbow,foot

def suspended_geometry(skin,lift,sway,wiggle,effort,bounce):
    """Pure joint geometry shared by rendering and regression checks."""
    torso=held_part(skin,'torso')
    w,h=torso.size
    (cx,ny),_=contour(skin)
    # The face/neck stays still where held. Torque makes the body swing
    # below it, with a small gravity-responsive settling offset.
    ang=-.24*sway*lift + .075*effort*sin(2*pi*wiggle) + .055*bounce
    neck=(cx,ny-6.+2.*lift+1.7*bounce*lift)
    c=cos(ang);s=sin(ang)
    def pt(dx,dy):return (neck[0]+c*dx-s*dy,neck[1]+s*dx+c*dy)
    p=2*pi*wiggle
    # Front paws alternately curl upward in a tiny grasp, release and hang.
    # Back legs independently kick outward/down on the opposing beats.
    limbs=[]
    for side,left in ((-1,True),(1,False)):
        off=0. if left else pi
        ph=p+off
        grip=max(0.,sin(ph+.35))**2.1*effort
        kick=max(0.,sin(ph+1.42))**1.8*effort
        # Slow body sway affects gravity direction independently from kick.
        fore=pt(side*w*.29,h*.30)
        hind=pt(side*w*.31,h*.68)
        fore_upper=side*(.18+.15*sin(ph*.48)+.52*grip)+ang*.18+.15*sway
        fore_lower=fore_upper-side*(.38+.98*grip)+.10*sin(ph+1.3)+.22*bounce
        hind_upper=side*(.62+.50*kick)+.12*sway
        hind_lower=side*(.10-1.02*kick)+.18*sin(ph+.7)+.22*bounce
        limbs.append((left,fore,fore_upper,fore_lower,hind,hind_upper,hind_lower))
    # The genuine root is well inside the lower torso, never on its edge.
    tail_root=pt(w*.23,h*.72)
    return neck,ang,tail_root,tuple(limbs)

@lru_cache(maxsize=160)
def _held(skin,lift,sway,tail,wiggle,blink,effort,bounce,dizziness=None):
    if lift<=0:
        return _neutral(skin) if dizziness is None else dizzy_pet(skin,0.,dizziness=dizziness)
    top=_head(skin,blink,sway,effort,wiggle,dizziness)
    torso=held_part(skin,'torso');w,h=torso.size
    neck,ang,tail_root,limbs=suspended_geometry(skin,lift,sway,wiggle,effort,bounce)
    canvas=Image.new('RGBA',(SIZE,SIZE))
    front=Image.new('RGBA',(SIZE,SIZE))
    # An entire independent authored tail. The dense root never leaves the
    # same transformed torso joint, regardless of shake, swing or bounce.
    whole=full_tail(skin)
    root=(whole.width*.19,whole.height*.74)
    wag=(.37*tail+.14*sin(2*pi*wiggle-.65))*lift
    gravity={'leopard':.46,'crested':.71,'fat_tail':.33,'gargoyle':.61,'giant':.36}[skin]
    put(canvas,whole,root,tail_root,ang+gravity*lift+wag,scale=1.02)
    # Back limbs sit behind torso, so the hips are naturally occluded.
    for left,fore,fa,fb,hind,ha,hb in limbs:
        _limb(front,skin,'hind',left,hind,ha,hb)
    put(front,torso,(w*.5,h*.10),neck,ang)
    for left,fore,fa,fb,hind,ha,hb in limbs:
        _limb(front,skin,'front',left,fore,fa,fb)
    front.alpha_composite(top)
    canvas.alpha_composite(front)
    # Authored foreground pixels remain byte-identical as the tail moves
    # behind them. Only antialiased outline pixels may softly composite.
    canvas.paste(front,mask=front.getchannel('A').point(lambda v:255 if v>=230 else 0))
    # Only the short initial lift/release transition mixes the neutral
    # lower-body view with the actual rig at its jointed entry pose. Face
    # artwork is the same fixed texture, not a photo morph.
    if lift<.13:
        # As the lower body settles into its seated artwork, keep the same
        # spiral face on both sides of the brief transition.
        if dizziness is None:neutral=_neutral(skin)
        else:
            from .sprites import sprite
            neutral=compact_head(spiral_eye(sprite(skin,'idle',0),skin,*dizziness),skin)
        blend=Image.blend(neutral.convert('RGBa'),canvas.convert('RGBa'),smooth(lift/.13)).convert('RGBA')
        blend.alpha_composite(top)
        canvas=blend
    return canvas if dizziness is None else orbit_stars(canvas,skin,*dizziness)

def held_pet(skin,lift,sway,tail,wiggle,blink,effort=0.,bounce=0.,*,dizziness=None):
    """All channels are independent: lift/effort/blink 0..1, sway/tail/
    bounce -1..1, wiggle phase cycles. No head/body scale during drag."""
    lift=round(clamp(lift)*40)/40
    if dizziness is not None:
        dizziness=(round(dizziness[0]*96)/96,round(clamp(dizziness[1])*40)/40)
    if lift<=0 and dizziness is None:return _neutral(skin)
    return _held(skin,lift,round(clamp(sway,-1,1)*32)/32,
        round(clamp(tail,-1,1)*32)/32,round((wiggle%1.)*48)/48,round(clamp(blink)*16)/16,
        round(clamp(effort)*20)/20,round(clamp(bounce,-1,1)*20)/20,dizziness)

# Actual open iris centers in original 384x384 idle art (before compact head).
EYES={'leopard':((142,93,10,12),(204,93,10,12)),
      'crested':((148,84,12,14),(214,84,12,14)),
      'fat_tail':((139,94,10,12),(203,94,10,12)),
      'gargoyle':((146,70,11,14),(213,70,11,14)),
      'giant':((146,78,12,13),(222,78,12,13))}
IRIS={'leopard':(154,143,96),'crested':(177,112,53),'fat_tail':(170,108,56),
      'gargoyle':(187,103,51),'giant':(154,145,86)}

def spiral_eye(base,skin,phase,strength):
    """Local vector spiral replaces only the tiny iris center while dizzy.
    The felt eyelid, eyelash, eyebrow and original white catchlight survive."""
    if strength<.015:return base
    out=base.copy();color=IRIS[skin]
    N=4
    for i,(cx,cy,rx,ry) in enumerate(EYES[skin]):
        w,h=2*rx+4,2*ry+4
        box=(cx-rx-2,cy-ry-2,cx+rx+2,cy+ry+2)
        old=base.crop(box)
        layer=Image.new('RGBA',(w*N,h*N))
        d=ImageDraw.Draw(layer)
        x0,y0=w*N/2,h*N/2
        # Warm glass iris center with a darker softly rounded rim.
        d.ellipse((x0-rx*N,y0-ry*N,x0+rx*N,y0+ry*N),fill=(*color,246))
        # One bold little rotating spiral, not X-shaped scary eyes.
        pts=[]
        theta0=phase*2*pi*1.7+(pi*.2 if i else 0.)
        for j in range(96):
            t=j/95;theta=theta0+t*2*pi*1.65
            radius=.10+.73*t
            pts.append((round(x0+rx*N*radius*cos(theta)),round(y0+ry*N*radius*sin(theta))))
        d.line(pts,fill=(48,30,24,255),width=round(2.65*N),joint='curve')
        layer=layer.resize((w,h),Image.Resampling.LANCZOS)
        mask=layer.getchannel('A').point(lambda v:round(v*strength))
        # Preserve the original glass catchlight and never leak eye fill into
        # bright surrounding fur. The original iris ellipse is traced above.
        pp=old.load();mp=mask.load()
        for y in range(h):
            for x in range(w):
                r,g,b,a=pp[x,y];lum=(r+g+b)/3
                chroma=max(r,g,b)-min(r,g,b)
                white=clamp((lum-140)/65)*clamp((90-chroma)/50)
                mp[x,y]=round(mp[x,y]*(1-white)*(a/255))
        out.paste(layer,box[:2],mask)
    return out

def star(layer,cx,cy,r,angle,opacity):
    """Readable tiny 4-ray amber stars with dark edge, never over pupils."""
    d=ImageDraw.Draw(layer);pts=[]
    for i in range(8):
        a=angle+i*pi/4
        rad=r if not i%2 else r*.31
        pts.append((round(cx+rad*cos(a)),round(cy+rad*sin(a))))
    d.polygon(pts,fill=(255,211,84,round(255*opacity)),outline=(143,86,49,round(240*opacity)))

def orbit_stars(out,skin,cycle,strength):
    """Use the same large orbit on held and seated artwork."""
    cx,cy=held_anchor(skin)
    anchor_y=out.getchannel('A').point(lambda v:255 if v>64 else 0).getbbox()[1]+6.
    behind=Image.new('RGBA',(SIZE,SIZE));front=Image.new('RGBA',(SIZE,SIZE))
    for i in range(3):
        angle=2*pi*(cycle*1.28+i/3.)
        x=cx+55*cos(angle)
        y=max(13.,anchor_y-15+12*sin(angle))
        radius=(10.5+2.0*sin(angle+.7))*smooth(strength)
        star(behind if sin(angle)<0 else front,x,y,radius,angle*.6,strength)
    behind.alpha_composite(out);behind.alpha_composite(front)
    return behind

@lru_cache(maxsize=140)
def _dizzy(skin,phase,dizziness=None):
    if (phase<=0 or phase>=1) and dizziness is None:return _neutral(skin)
    from .sprites import sprite,front_layers,front_compose
    from .rig import bend_isolated_tail,TAIL_MOTION
    pivot,base,_,neutral_tail=front_layers(skin)
    envelope=smooth(phase/.095)*(1-smooth((phase-.69)/.31))
    cycle,strength=dizziness if dizziness is not None else (phase,envelope)
    motion=strength*smooth(phase/.10) if dizziness is not None else envelope
    a=2*pi*phase*2.5
    # Strong spiral pupils are visible for the middle of recovery. A small
    # relief blink and a changing mouth/face settle during the final beat.
    out=spiral_eye(base,skin,cycle,strength)
    blink=.85*max(0.,sin(a-1.3))**12*smooth((phase-.82)/.18)
    if blink>.07:out=eye_patch(out,sprite(skin,'idle',3),skin,'idle',blink)
    out=mouth_bow(out,skin,2.6*motion*sin(a+.2))
    out=head_layer(out,skin,'idle',.68*motion*sin(a),.34*motion*cos(a))
    # The seated recovery head sways; its original tail geometry is
    # independent. Compact only the tail-free body and apply the tail's own
    # joint motion afterwards, retaining the approved eye/stars overlay.
    body=compact_head(out,skin)
    part=bend_isolated_tail(neutral_tail,pivot,.29*motion*sin(a-.7),
                           .24*motion*sin(a-1.4),TAIL_MOTION[skin],'idle')
    out=front_compose(body,part,pivot=pivot)
    return orbit_stars(out,skin,cycle,strength)

def dizzy_pet(skin,phase,*,dizziness=None):
    if dizziness is not None:
        dizziness=(round(dizziness[0]*96)/96,round(clamp(dizziness[1])*40)/40)
    return _dizzy(skin,round(clamp(phase)*96)/96,dizziness)
