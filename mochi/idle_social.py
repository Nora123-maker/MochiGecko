"""Independent, identity-locked idle gestures for Mochi.

Every pose starts from the same neutral artwork; iris details and patches come
from the actual installed skin. Eyes, forepaws, neck, and little tongue move
locally; no sequence-wide dissolve, global scaling, or generated frame swaps.
The closed-timing ground gecko action differs from arboreal spectacle cleaning.
"""
from functools import lru_cache
from math import hypot,sin,pi
from PIL import Image, ImageDraw, ImageFilter
from mochi.rig import (EYES, flexible_patch, smooth, clamp, split_layer, rigid, root_patch)
from mochi.proportions import compact_head, contour, scaled_point, HEAD_SCALE
from mochi.actions import HEAD, MOUTH
from mochi.skins import family

STATES=('idle_scan','idle_stretch','idle_eye')
ARBOREAL={'crested','gargoyle','giant'}

# Deliberately trace only each foreground arm and paw. The pads move a few
# pixels as the elbow extends, while the shoulder socket stays planted.
PAW_GEOMETRY={
 'leopard':(((146,143),((132,131),(155,131),(166,151),(166,181),(155,188),(129,185),(126,173),(130,153))),
            ((206,143),((195,130),(218,132),(227,151),(228,180),(216,188),(190,186),(188,173),(192,151)))),
 'fat_tail':(((142,145),((128,133),(152,133),(163,153),(164,184),(150,188),(124,185),(124,173),(128,153))),
             ((203,145),((191,132),(215,134),(224,151),(224,182),(212,188),(187,186),(185,173),(189,153)))),
 'crested':(((148,139),((133,124),(157,127),(169,152),(166,184),(156,189),(129,185),(126,172),(130,147))),
            ((201,137),((189,126),(213,127),(222,149),(222,182),(211,190),(185,186),(181,172),(185,148)))),
 'gargoyle':(((146,135),((132,122),(156,125),(166,148),(166,181),(153,188),(126,185),(124,172),(129,147))),
             ((205,134),((193,123),(218,126),(227,147),(225,182),(212,189),(187,185),(184,172),(188,147)))),
 'giant':(((150,138),((135,126),(161,127),(172,151),(171,184),(157,190),(128,187),(127,171),(132,147))),
          ((210,138),((195,125),(223,128),(231,149),(231,181),(215,190),(190,187),(186,172),(190,148)))),
}
# Eye interior radii are measured in source-stage coordinates. They're not
# generic circular clip-art: broad/long giant eyes keep their original size.
EYE_RADII={'leopard':(15.,15.),'fat_tail':(15.5,15.),'crested':(14.5,15.5),
           'gargoyle':(14.5,15.8),'giant':(17.,15.8)}

def ramp(p,a,b):return smooth((p-a)/max(.0001,b-a))
def pulse(p,a,b,c,d):return ramp(p,a,b)*(1.-ramp(p,c,d))
def curve(points,p):
    """Smooth position saccades separated by actual gaze holds."""
    if p<=points[0][0]:return points[0][1]
    for (a,x),(b,y) in zip(points,points[1:]):
        if p<=b:
            t=smooth((p-a)/max(.0001,b-a));return x+(y-x)*t
    return points[-1][1]

@lru_cache(maxsize=5)
def _compact_anchors(skin):
    pivot,_=contour(skin)
    scale=HEAD_SCALE[skin]
    eyes=tuple(scaled_point(q,pivot,scale) for q in EYES[(skin,'idle')])
    mouth=scaled_point(MOUTH[skin],pivot,scale)
    hp,poly=HEAD[skin]
    head=(scaled_point(hp,pivot,scale),tuple((round(x),round(y)) for x,y in (scaled_point(q,pivot,scale) for q in poly)))
    return eyes,mouth,head,scale

@lru_cache(maxsize=10)
def _base(skin,closed=False):
    from mochi.sprites import sprite
    return compact_head(sprite(skin,'idle',3 if closed else 0),skin)

@lru_cache(maxsize=30)
def _lid_mask(r,amount):
    mask=Image.new('L',(2*r,2*r));d=ImageDraw.Draw(mask)
    d.ellipse((1,1,2*r-2,2*r-2),fill=255)
    bottom=round(2*r*clamp(amount+.12))
    if bottom<2*r:d.rectangle((0,bottom,2*r,2*r),fill=0)
    return mask.filter(ImageFilter.GaussianBlur(1.2))

def _blink(base,skin,amount,eye=None):
    if amount<.035:return base
    eyes,_,_,scale=_compact_anchors(skin)
    r=round(21*scale);closed=_base(skin,True)
    out=base.copy()
    for n,(cx,cy) in enumerate(eyes):
        if eye is not None and eye!=n:continue
        cx,cy=round(cx),round(cy);box=(cx-r,cy-r,cx+r,cy+r)
        out.paste(closed.crop(box),(cx-r,cy-r),_lid_mask(r,round(amount*28)/28))
    return out

@lru_cache(maxsize=20)
def _gaze_geometry(skin,eye):
    eyes,_,_,scale=_compact_anchors(skin)
    cx,cy=eyes[eye];rx,ry=(v*scale for v in EYE_RADII[skin])
    l,t=round(cx-rx-1),round(cy-ry-1);r,b=round(cx+rx+1),round(cy+ry+1)
    xs=list(range(l,r,2))+[r];ys=list(range(t,b,2))+[b]
    # Translate central pupil+iris texture. The annular rim is anchored, so
    # eyelid and sclera never shear when the gaze flicks sideways.
    verts=[]
    for y in ys:
        for x in xs:
            dist=hypot((x-cx)/rx,(y-cy)/ry)
            weight=1-smooth((dist-.40)/.56)
            verts.append((x,y,weight))
    cols=len(xs)
    cells=[((x-l,y-t,xx-l,yy-t),j*cols+i,(j+1)*cols+i,(j+1)*cols+i+1,j*cols+i+1)
           for j,(y,yy) in enumerate(zip(ys,ys[1:])) for i,(x,xx) in enumerate(zip(xs,xs[1:]))]
    return (l,t,r,b),verts,cells

def _gaze(base,skin,x,y):
    if max(abs(x),abs(y))<.008:return base
    out=base.copy()
    # Small but readable eye saccades even after the face compact transform.
    dx=3.7*clamp(x,-1.,1.);dy=2.7*clamp(y,-1.,1.)
    for eye in (0,1):
        (l,t,r,b),verts,cells=_gaze_geometry(skin,eye)
        shifted=[(u-dx*w,v-dy*w) for u,v,w in verts]
        mesh=[(box,(*shifted[i],*shifted[j],*shifted[k],*shifted[m])) for box,i,j,k,m in cells]
        patch=base.transform((r-l,b-t),Image.Transform.MESH,mesh,Image.Resampling.BICUBIC)
        out.paste(patch,(l,t))
    return out

# Moss's actual compact idle artwork. Tight cheek contour never includes
# the nearby right-side tail tuft; generous lower chin overlap at the neck.
_GIANT_HEAD=((184,123),((108,28),(256,28),(256,96),(249,106),(240,113),
    (226,120),(212,125),(193,128),(175,128),(157,126),(141,122),
    (127,116),(116,107),(108,96)))
_GIANT_WAVE=((153,169),((141,166),(166,166),(173,178),
    (178,203),(128,203),(128,186),(132,176)))

def _giant_head(base,dx,dy,angle):
    if max(abs(dx),abs(dy),abs(angle))<.015:return base
    pivot,poly=_GIANT_HEAD
    body,head=split_layer(base,poly)
    # The unscaled face is one rigid part; no elastic warping of patches.
    # Tiny neck overlap retains the fixed shoulder under the moving chin.
    body.alpha_composite(root_patch(base,pivot,19,9))
    body.alpha_composite(rigid(head,angle,pivot,dx,dy))
    return body

def giant_social(state,phase,look_x=0.,look_y=0.):
    """Moss social poses use the single compact neutral coat, never social
    snapshots. Greeting, sniff, loaf and sleep share that exact source."""
    from mochi.sprites import front_layers,front_compose
    tail_pivot,_,base,tail=front_layers('giant')
    p=clamp(phase)
    if state=='wave':
        if p<=0 or p>=1:return _base('giant')
        up=pulse(p,.04,.24,.71,.96)
        if up<.001:return _base('giant')
        pivot,poly=_GIANT_WAVE
        base=_base('giant') # wave paw is disjoint from the tail
        body,paw=split_layer(base,poly)
        # Lift the same furry toes at the shoulder and wave in two modest arcs.
        angle=-28.*up+12.*up*sin(p*6*pi)
        body.alpha_composite(root_patch(base,pivot,10,7))
        body.alpha_composite(rigid(paw,angle,pivot,-1.5*up,-4.5*up))
        return body
    if state=='sniff':
        k=sin(pi*p)
        return front_compose(_giant_head(_gaze(base,'giant',.5*look_x,.4*look_y),
                           .9*look_x*k,-2.4*k,-1.6*look_x*k),tail,pivot=tail_pivot)
    if state in ('settle','sleep'):
        # The same head settles onto its original paws. Sleep changes only
        # the little closed-eyelid patch, never the coat or head dimensions.
        sleepy=state=='sleep'
        im=_blink(base,'giant',1. if sleepy else .30)
        return front_compose(_giant_head(im,-3. if sleepy else -1.,37. if sleepy else 33.,
                           5.5 if sleepy else 2.),tail,pivot=tail_pivot)
    raise ValueError(state)

def _head(base,skin,side,vertical,angle):
    if max(abs(side),abs(vertical),abs(angle))<.015:return base
    _,_,(pivot,poly),_=_compact_anchors(skin)
    # Move the neck/head itself, not the full sprite or a scaled snapshot.
    return flexible_patch(base,tuple(poly),pivot,angle,dx=side,dy=vertical)

def _stretch_paw(base,skin,n,amount):
    if amount<.008:return base
    pivot,poly=PAW_GEOMETRY[skin][n]
    sign=1 if n else -1
    # One recognizable reaching stretch, then a smaller balancing reach.
    # The local mesh is continuous through the forearm/shoulder, not a
    # detached cutout. The lead pad moves about 6–8 source-stage px.
    lead=1. if n==0 else .62
    return flexible_patch(base,poly,pivot,sign*6.7*amount*lead,
                          dx=sign*5.25*amount*lead,dy=6.0*amount*lead)

def _bezier(q,t):
    a,b,c,d=q
    u=1-t
    return (u*u*u*a[0]+3*u*u*t*b[0]+3*u*t*t*c[0]+t*t*t*d[0],
            u*u*u*a[1]+3*u*u*t*b[1]+3*u*t*t*c[1]+t*t*t*d[1])

def _tongue_curve(base,skin,eye,amount):
    """An eyelidless gecko cleans its spectacle with a tiny curved tongue.
    A local tapered pink strip emerges from the mouth corner and reaches the
    eye's lower inside edge; no eye closure or extended upright snake tongue.
    """
    if amount<.025:return base
    sign=1 if eye else -1
    eyes,(mx,my),_,scale=_compact_anchors(skin)
    ex,ey=eyes[eye]
    start=(mx+sign*13*scale,my+scale)
    # Contact the lower inner sclera/iris edge, not the centre of the eye.
    target=(ex-sign*6*scale,ey+6*scale)
    q=(start,(start[0]+sign*7,start[1]+1),
       (target[0]+sign*3,target[1]+6),target)
    steps=max(4,int(22*amount))
    center=[_bezier(q,i*amount/steps) for i in range(steps+1)]
    if hypot(center[-1][0]-start[0],center[-1][1]-start[1])<.65:return base
    l=max(0,int(min(x for x,y in center))-7);t=max(0,int(min(y for x,y in center))-7)
    r=min(384,int(max(x for x,y in center))+8);b=min(384,int(max(y for x,y in center))+8)
    n=4;layer=Image.new('RGBA',((r-l)*n,(b-t)*n));d=ImageDraw.Draw(layer)
    def coord(q):return (round((q[0]-l)*n),round((q[1]-t)*n))
    def outline(radius):
        left=[];right=[]
        for i,(x,y) in enumerate(center):
            ax,ay=center[max(0,i-1)];bx,by=center[min(steps,i+1)]
            vx,vy=bx-ax,by-ay;mag=max(.01,hypot(vx,vy))
            width=radius*(1-.25*i/steps)*min(1.,.45+amount)
            nx,ny=-vy/mag*width,vx/mag*width
            left.append(coord((x+nx,y+ny)));right.append(coord((x-nx,y-ny)))
        return left+right[::-1]
    tip=center[-1]
    # Subtle dark rim, softly shaded pink flesh and a tiny rounded moist tip.
    d.polygon(outline(3.0),fill=(141,78,80,238))
    tx,ty=coord(tip);rt=round(2.2*n*min(1.,.45+amount))
    d.ellipse((tx-rt,ty-rt,tx+rt,ty+rt),fill=(190,105,110,248))
    d.polygon(outline(2.45),fill=(218,133,139,250))
    ri=max(1,rt-round(.5*n))
    d.ellipse((tx-ri,ty-ri,tx+ri,ty+ri),fill=(220,138,141,250))
    if len(center)>6:
        d.line([coord(v) for v in center[2:-1]],fill=(239,170,168,175),width=max(1,n//2))
    patch=layer.resize((r-l,b-t),Image.Resampling.LANCZOS)
    out=base.copy();out.alpha_composite(patch,(l,t))
    return out


def idle_social(skin,state,phase):
    """Return a 384x384 RGBA articulated front-view gesture.

    Suggested natural durations: idle_scan 3.4 s, idle_stretch 2.7 s,
    idle_eye 2.2 s. No function writes assets or advances scheduler state.
    Endpoint bytes exactly match the neutral compact front-facing renderer.
    """
    if state not in STATES:raise ValueError(state)
    p=clamp(phase)
    base=_base(skin)
    if p<=0. or p>=1.:return base
    from mochi.sprites import front_layers,front_compose
    tail_pivot,_,im,tail=front_layers(skin)
    gx=gy=lean_x=lean_y=tilt=blink=0.
    if state=='idle_scan':
        # Iris leads movement; head slowly turns after it. A brief left-high
        # gaze, then look right, then return smoothly to attention.
        gx=curve(((0,0),(.065,-1),(.265,-1),(.36,-.74),(.425,1),(.66,1),(.78,.65),(.86,0),(1,0)),p)
        gy=curve(((0,0),(.09,-.3),(.20,-.78),(.32,-.78),(.43,.32),(.67,.32),(.80,-.2),(.9,0),(1,0)),p)
        lean_x=3.6*curve(((0,0),(.08,0),(.22,-1),(.33,-1),(.41,-.6),(.56,1),(.70,1),(.86,.28),(1,0)),p)
        lean_y=gy*1.55;tilt=lean_x*1.38
        if skin not in ARBOREAL:
            blink=max(pulse(p,.285,.325,.345,.395),pulse(p,.82,.852,.87,.92))
    elif state=='idle_stretch':
        # A true local forepaw extension, not a frame-wide pulse/zoom.
        left=pulse(p,.06,.28,.58,.84);right=pulse(p,.13,.34,.61,.91)
        im=_stretch_paw(im,skin,0,left)
        im=_stretch_paw(im,skin,1,right)
        ext=pulse(p,.07,.35,.61,.91)
        lean_y=4.0*ext;lean_x=.9*left-.9*right
        tilt=-2.1*pulse(p,.22,.40,.57,.75)
        gx=-.14*left+.14*right;gy=.65*ext
        if skin not in ARBOREAL:blink=.94*pulse(p,.31,.40,.55,.66)
    else:
        if skin in ARBOREAL:
            # Two brief licks, with independent gaze and a tiny neck tilt;
            # eyelidless geckos leave their ocular spectacle visible.
            lick_left=pulse(p,.14,.235,.270,.37)
            lick_right=pulse(p,.55,.63,.665,.765)
            gx=-.80*lick_left+.80*lick_right
            gy=.28*(lick_left+lick_right)
            lean_x=-1.2*lick_left+1.2*lick_right
            tilt=-2.5*lick_left+2.5*lick_right
        else:
            # Ground-dwelling eublepharid geckos have actual eyelids. Give
            # them tiny independent winks, then a curious sniff and one blink.
            gx=-.42*pulse(p,.05,.15,.29,.46)+.34*pulse(p,.58,.7,.8,.95)
            gy=.24*pulse(p,.23,.35,.65,.85)
            lean_y=-2.7*pulse(p,.30,.43,.56,.73)
            tilt=-1.9*pulse(p,.12,.29,.4,.51)
            im=_blink(im,skin,pulse(p,.13,.20,.25,.34),eye=0)
            im=_blink(im,skin,pulse(p,.45,.52,.58,.67),eye=1)
            blink=pulse(p,.74,.80,.84,.94)
    # Gaze and eyelids are layered on the same original eye art. Do not move
    # the texture of an already closed lid when ground gecko is winking.
    if not (state=='idle_eye' and skin not in ARBOREAL and (.136<p<.34 or .456<p<.67)):
        im=_gaze(im,skin,gx,gy)
    if blink:
        im=_blink(im,skin,blink)
    if state=='idle_eye' and skin in ARBOREAL:
        im=_tongue_curve(im,skin,0,lick_left)
        im=_tongue_curve(im,skin,1,lick_right)
    im=_head(im,skin,lean_x,lean_y,tilt)
    # Leave the freed tail at its original compact neutral position during
    # these short gestures. The normal idle tail rig resumes at the identical
    # endpoint; applying its source-space mask after head compaction can
    # create a cut near the fragile tail tip.
    return front_compose(im,tail,pivot=tail_pivot)
