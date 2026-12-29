"""Texture-locked character acting.
All action poses use the SAME idle artwork, not a morph between independently
generated drawings. Only articulated head, eye/paw/tail layers and props move.
"""
from functools import lru_cache
from math import sin,pi,hypot
from PIL import Image,ImageDraw,ImageFilter,ImageChops
from .rig import smooth,tail_layer,eyeballs,eye_patch,rigid,split_layer,paw_layer,isolated_tail,bend_isolated_tail,TAIL_MOTION
from .expression import mouth_bow
from .skins import family

# Each polygon encloses the head right down to the chin, with a little neck
# overlap. The head is translated as a rigid layer; its spots never migrate.
HEAD={
 'leopard':((171,128),[(80,30),(232,30),(240,77),(237,102),(231,120),(213,132),(191,138),(153,138),(130,134),(112,124),(99,108),(90,83)]),
 'crested':((178,124),[(80,9),(253,9),(259,60),(256,94),(245,111),(227,124),(205,130),(172,132),(147,125),(124,115),(106,102),(95,82)]),
 'fat_tail':((171,131),[(80,31),(235,31),(243,74),(241,100),(234,122),(207,135),(183,141),(152,139),(128,134),(107,123),(94,106),(88,80)]),
 'gargoyle':((177,120),[(81,0),(248,0),(254,54),(253,87),(245,102),(228,117),(211,124),(172,127),(147,123),(122,114),(103,101),(92,76)]),
 'giant':((185,120),[(80,0),(264,0),(270,60),(266,89),(257,106),(235,119),(214,126),(174,128),(148,124),(123,115),(104,102),(90,77)]),
}
MOUTH={'leopard':(169,110),'crested':(175,104),'fat_tail':(171,111),'gargoyle':(176,96),'giant':(182,97)}
# Measured center lip positions in the compact neutral artwork.
FRUIT_MOUTH={'crested':(176.5,112.3),'gargoyle':(177.,105.8),'giant':(183.5,106.5)}
# Coordinates of the unchanged food art in the canonical feed source frame.
PROPS={
 'leopard':((252,165,284,191),[(252,177),(256,166),(268,166),(279,171),(284,185),(270,191),(255,184)]),
 'fat_tail':((253,161,286,193),[(253,174),(259,161),(276,166),(285,179),(286,191),(272,193),(255,188)]),
 'crested':((125,162,185,192),[(126,173),(134,166),(151,163),(174,166),(183,173),(181,184),(174,190),(136,190),(128,185)]),
 'gargoyle':((120,158,180,192),[(120,173),(126,164),(148,160),(168,163),(179,173),(177,185),(168,190),(134,190),(123,183)]),
 'giant':((118,158,182,192),[(119,170),(127,162),(148,160),(169,163),(181,173),(178,185),(170,191),(131,191),(121,183)]),
}

@lru_cache(maxsize=5)
def source_prop(skin):
    from .sprites import sprite
    (l,t,r,b),poly=PROPS[skin]
    im=sprite(skin,'feed',0).crop((l,t,r,b))
    mask=Image.new('L',im.size);ImageDraw.Draw(mask).polygon([(x-l,y-t) for x,y in poly],fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(.45))
    im.putalpha(ImageChops.multiply(im.getchannel('A'),mask))
    return im


@lru_cache(maxsize=3)
def ground_bowl(skin):
    """A separate ceramic bowl with no paws baked into the prop."""
    colors={'crested':(117,166,154),'gargoyle':(126,150,137),'giant':(127,161,136)}
    r,g,b=colors[skin]
    n=4;w,h=58,27
    im=Image.new('RGBA',(w*n,h*n));d=ImageDraw.Draw(im)
    def e(coords,fill,outline=None,width=1):
        d.ellipse(tuple(round(v*n) for v in coords),fill=fill,outline=outline,width=width*n)
    # Rounded ceramic side, floor contact and shallow lip.
    e((4,5,w-4,h-1),(r-29,g-29,b-27,255))
    for y in range(8,24):
        k=(y-8)/16;left=4+5*k*k;right=w-left
        tone=round(15-33*k)
        d.line((round(left*n),y*n,round(right*n),y*n),
               fill=(r+tone,g+tone,b+tone,255),width=n)
    e((3,1,w-3,17),(211,221,195,255))
    e((6,3,w-6,15),(98,129,106,255))
    e((8,5,w-8,14),(219,134,43,255))
    e((12,5,w-12,12),(237,162,66,255))
    e((16,5,31,8),(249,187,93,255))
    d.arc((6*n,1*n,(w-6)*n,17*n),start=15,end=165,fill=(226,232,210,255),width=2*n)
    return im.resize((w,h),Image.Resampling.LANCZOS)

def ramp(p,a,b):
    return smooth((p-a)/max(.0001,b-a))

def pulse(p,a,b,c,d):
    return ramp(p,a,b)*(1-ramp(p,c,d))

def mouth_tongue(im,x,y,length,angle=0):
    """A tiny separate pink tongue, not an opening stretched across the face."""
    if length<.6:return im
    n=3;layer=Image.new('RGBA',(42*n,42*n));d=ImageDraw.Draw(layer)
    cx=21*n;top=7*n;end=top+round(length*n);half=3.8*n
    d.rounded_rectangle((round(cx-half),top,round(cx+half),end+2*n),radius=round(half),fill=(111,59,60,255))
    d.rounded_rectangle((round(cx-half+1*n),top+n,round(cx+half-1*n),end+n),radius=round((half-1*n)),fill=(217,133,134,255))
    if length>5:d.line((cx,top+2*n,cx,end-2*n),fill=(240,172,164,220),width=n)
    layer=layer.resize((42,42),Image.Resampling.LANCZOS)
    if angle:layer=layer.rotate(angle,Image.Resampling.BICUBIC,center=(21,7))
    out=im.copy();out.alpha_composite(layer,(round(x-21),round(y-7)));return out

def fruit_tongue(im,start,puree,amount,phase=.37):
    # Flattened tongue: broad at lip, narrow waist, rounded spoon tip.
    if amount<.025:return im
    x,y=start;tx,ty=puree;y0=y-1.5
    dx=tx-x;dy=ty-y0
    if hypot(dx,dy)<1:return im
    n=4;l=max(0,int(min(x,tx)-10));t=max(0,int(y0-6))
    r=min(im.width,int(max(x,tx)+10));b=min(im.height,int(max(y,ty)+6))
    layer=Image.new('RGBA',((r-l)*n,(b-t)*n));d=ImageDraw.Draw(layer)
    def pt(q):return (round((q[0]-l)*n),round((q[1]-t)*n))
    def ellipse(cx,cy,rx,ry,fill):
        d.ellipse((*pt((cx-rx,cy-ry)),*pt((cx+rx,cy+ry))),fill=fill)
    ellipse(x,y-1.1,3.7*amount,2.25*amount,(82,48,42,240))
    sign=1. if phase<.49 else -1.
    stations=24;path=[]
    for k in range(stations+1):
        f=k/stations*amount
        bend=sign*(2.4*sin(pi*f)-.65*sin(2*pi*f))
        path.append((x+dx*f+bend,y0+dy*f))
    widths=((0.,3.9),(.18,3.6),(.42,2.55),(.62,2.9),(.78,4.15),(.89,3.75),(.97,2.25),(1.,.1))
    def width(q):
        for (lo,w0),(hi,w1) in zip(widths,widths[1:]):
            if q<=hi:return w0+(w1-w0)*smooth((q-lo)/(hi-lo))
        return .1
    normals=[]
    for k,(cx,cy) in enumerate(path):
        ax,ay=path[max(0,k-1)];bx,by=path[min(stations,k+1)]
        v=hypot(bx-ax,by-ay) or 1.;normals.append((-(by-ay)/v,(bx-ax)/v))
    def edge(k,factor):
        cx,cy=path[k];nx,ny=normals[k]
        w=width(k/stations)*min(1.,.38+.62*amount)*factor
        return pt((cx+nx*w,cy+ny*w))
    shape=[edge(k,-1) for k in range(stations+1)]+[edge(k,1) for k in range(stations,-1,-1)]
    d.polygon(shape,fill=(156,85,87,247))
    for k in range(stations):
        q=(k+.5)/stations
        for j in range(8):
            u=-.88+j*.22;v=u+.22
            z=1-abs((u+v)/2+.13)
            color=(round(184+29*z+18*q),round(104+27*z+17*q),round(112+24*z+13*q),255)
            d.polygon((edge(k,u),edge(k+1,u),edge(k+1,v),edge(k,v)),fill=color)
    k=round(stations*.74);cx,cy=path[k]
    glow=smooth((amount-.35)/.15)
    if glow>0:ellipse(cx-.55,cy,1.2,.65,(243,177,172,round(200*glow)))
    patch=layer.resize((r-l,b-t),Image.Resampling.LANCZOS)
    alpha=patch.getchannel('A')
    cut=max(0,min(patch.height,round(y-4.5)-t))
    alpha.paste(0,(0,0,patch.width,cut));patch.putalpha(alpha)
    out=im.copy();out.alpha_composite(patch,(l,t))
    return out

def prop_at(im,prop,x,y,visible=1):
    if visible<=0:return im
    if visible<1:prop=prop.copy();prop.putalpha(prop.getchannel('A').point(lambda a:round(a*visible)))
    out=im.copy();out.alpha_composite(prop,(round(x-prop.width/2),round(y-prop.height/2)));return out

def act(skin,state,phase,compact=False):
    from .sprites import sprite
    p=max(0.,min(1.,phase))
    base=sprite(skin,'idle',0)
    from .proportions import compact_head, HEAD_SCALE, contour, scaled_point
    if p<=0 or p>=1:return compact_head(base,skin) if compact else base
    x,y=MOUTH[skin]
    tail=pulse(p,0,.10,.82,1.)*.32*sin(p*4*pi)
    if compact:
        from .sprites import front_layers,front_compose
        tp,im,_,neutral_tail=front_layers(skin)
    else:im=base
    tip=.32*sin(p*5*pi)*pulse(p,0,.1,.82,1)
    down=0.;dx=0.;tongue=0.;tilt=0.;blink=0.
    prop=None
    if state=='feed':
        prey=family(skin)=='leopard'
        if prey:
            # Attention, quick dip, snap, two short chew nods, then recover.
            down=18*pulse(p,.07,.29,.49,.83)+2.2*sin((p-.53)*62)*pulse(p,.48,.53,.73,.82)
            dx=5*pulse(p,.08,.27,.49,.78)
            snap=pulse(p,.25,.35,.44,.56)
            tongue=8*snap
            blink=.80*pulse(p,.35,.43,.49,.58)
            prop=source_prop(skin)
            leap=ramp(p,.23,.42)
            px=x+33*(1-leap)+dx;py=176*(1-leap)+(y+down+2)*leap
            # Creature genuinely moves to the mouth, then disappears inside.
            visible=pulse(p,.0,.075,.40,.48)
        else:
            # Two readable quick licks rather than a long slow-motion take.
            dip={'crested':48,'gargoyle':54,'giant':53}[skin] if compact else 20
            down=dip*pulse(p,.06,.27,.68,.91)+1.6*sin(p*20*pi)*pulse(p,.27,.32,.64,.69)
            tongue=(19 if compact else 17)*max(pulse(p,.29,.37,.40,.47),pulse(p,.51,.57,.61,.68))
            blink=.62*max(pulse(p,.31,.38,.40,.46),pulse(p,.53,.59,.61,.68))
            prop=ground_bowl(skin) if compact else source_prop(skin)
            # Separate ceramic bowl, anchored throughout feeding.
            px=FRUIT_MOUTH[skin][0] if compact else x
            # Bowl's lowest opaque pixel sits on the same ground line as
            # the gecko's feet, never held or moved by its dipping head.
            ground=base.getchannel('A').point(lambda a:255 if a>96 else 0).getbbox()[3]
            py=ground-prop.height/2 if compact else y+43
            visible=pulse(p,0,.07,.89,1.)
    elif state=='affection':
        dx=3*pulse(p,.07,.24,.68,.92)
        down=5*pulse(p,.08,.24,.72,.94)
        tilt=-3*pulse(p,.06,.28,.68,.94)
        tongue=8*max(pulse(p,.20,.30,.38,.48),pulse(p,.53,.60,.66,.76))
        blink=.95*pulse(p,.19,.29,.73,.91)
        im=paw_layer(im,skin,1,-.3,.85*pulse(p,.07,.24,.70,.92))
    elif state=='hunt':
        # Short focused dart, tongue snap, settle. Engine moves the animal
        # toward the real pointer; the artwork never changes spots.
        dx=6*pulse(p,.14,.31,.52,.85)
        down=11*pulse(p,.12,.31,.49,.83)
        tongue=13*pulse(p,.25,.38,.43,.58)
        blink=.65*pulse(p,.33,.41,.47,.62)
    else:raise ValueError(state)
    if blink:im=eye_patch(im,sprite(skin,'idle',3),skin,'idle',blink)
    else:im=eyeballs(im,skin,'idle',.22 if state=='hunt' else 0,.67*pulse(p,.04,.24,.72,.93))
    # Pose the foreground independently of the tail. In the compact
    # renderer the tail was isolated and proportioned at the neutral pose;
    # the moving-head mesh must never sample an already posed tail.
    moving=abs(down)>.12 or abs(dx)>.12 or abs(tilt)>.12
    if compact:
        # Establish the canonical proportions once, BEFORE motion.
        # This keeps the whole hind-leg and tail socket stationary even
        # during the large food dip. The compact forehead moves rigidly.
        body=compact_head(im,skin)
        if moving:
            cp,_=contour(skin)
            pivot,poly=HEAD[skin]
            pivot=scaled_point(pivot,cp,HEAD_SCALE[skin])
            # The neutral compact mesh is not a pure affine at the
            # outer silhouette. Keep the original broad upper contour;
            # otherwise a couple of forehead/crest pixels remain behind.
            fixed,head=split_layer(body,poly)
            fixed.alpha_composite(rigid(head,tilt,pivot,dx,down))
            body=fixed
        part=bend_isolated_tail(neutral_tail,tp,tail,tip,TAIL_MOTION[skin],'idle')
        im=front_compose(body,part,pivot=tp)
    elif moving:
        # Legacy unscaled action still has its original exact head pixels.
        pivot,poly=HEAD[skin]
        tp,cut,protected,part=isolated_tail(base,skin,'idle')
        foreground=im.copy()
        foreground.putalpha(ImageChops.multiply(im.getchannel('A'),ImageChops.invert(cut)))
        fixed,head=split_layer(foreground,poly)
        canvas=bend_isolated_tail(part,tp,tail,tip,TAIL_MOTION[skin],'idle')
        canvas.alpha_composite(fixed)
        canvas.alpha_composite(rigid(head,tilt,pivot,dx,down))
        im=canvas
    else:im=tail_layer(im,skin,'idle',tail,tip)
    mx,my=x+dx,y+down
    if compact:
        off=(round(dx),round(down))
        pivot,_=contour(skin,offset=off)
        mx,my=scaled_point((mx,my),pivot,HEAD_SCALE[skin])
        if state=='feed' and family(skin)=='leopard':
            px+=(mx-x-dx)*leap;py+=(my-y-down)*leap
    if compact and state=='feed' and skin in FRUIT_MOUTH:
        im=prop_at(im,prop,px,py,visible)
        cx,cy=FRUIT_MOUTH[skin]
        puree=(round(px-prop.width/2)+prop.width/2,
               round(py-prop.height/2)+9.)
        return fruit_tongue(im,(cx+round(dx),cy+round(down)),puree,tongue/19.,phase=p)
    im=mouth_tongue(im,mx,my,tongue,10 if state=='affection' else 0)
    if prop is not None:im=prop_at(im,prop,px,py,visible)
    return im

def angry_act(skin,phase):
    """Keep the neutral skin and transfer ONLY the authored expression.
    All markings outside the tiny eyes/muzzle stay from the same idle bitmap.
    """
    from .sprites import sprite
    from .rig import EYES
    from .expression import angry_life
    p=max(0.,min(1.,phase));base=sprite(skin,'idle',0)
    if p>=1:return base
    original=sprite(skin,'angry',0)
    strength=1. if p<.955 else 0.
    im=base.copy()
    x,y=MOUTH[skin]
    # Do not transfer the forehead or outer side markings. Use the authored
    # eyelid and pupils, and the little pout, on the identity-locked body.
    for cx,cy,rx,ry in [*( (cx,cy,24,21) for cx,cy in EYES[(skin,'idle')]),(x,y,27,11)]:
        box=(cx-rx,cy-ry,cx+rx,cy+ry)
        mask=Image.new('L',(rx*2,ry*2));d=ImageDraw.Draw(mask)
        d.ellipse((1,1,rx*2-2,ry*2-2),fill=255)
        mask=mask.filter(ImageFilter.GaussianBlur(1.8)).point(lambda a:round(a*strength))
        im.paste(original.crop(box),(box[0],box[1]),mask)
    im=angry_life(im,skin,p,sprite(skin,'idle',3))
    # Calm with one closing/reopening blink rather than translucent double
    # pupils. The same face is held throughout the transition.
    calm_blink=pulse(p,.90,.947,.962,.997)
    if calm_blink:im=eye_patch(im,sprite(skin,'idle',3),skin,'idle',calm_blink)
    return im
