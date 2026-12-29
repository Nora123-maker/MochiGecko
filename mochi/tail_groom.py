"""A texture-locked, articulated idle tail cuddle (2.65 seconds).

No generated full pose frames, no crossfade, no repainting.  The original
idle body, traced tail cutout, head, and right foreleg are independently
articulated, then drawn in the correct depth order.  A brief native tongue
gesture touches the distal tail; fully neutral endpoints return the exact
ordinary idle artwork.  Intended for integration in mochi/sprites.py.
"""
from math import sin,cos,pi,hypot,atan2,degrees
from functools import lru_cache
from PIL import Image,ImageChops,ImageDraw,ImageFilter
from mochi.rig import smooth,polygon_mask,isolated_tail,split_layer,rigid,root_patch,eyeballs,eye_patch,flexible_patch,SIZE
from mochi.actions import MOUTH,mouth_tongue
from mochi.proportions import compact_head,contour,scaled_point,HEAD_SCALE
def sprite(*args,**kwargs):
    # Lazy loader: safe even if mochi.sprites imports this action module.
    from mochi.sprites import sprite as load
    return load(*args,**kwargs)

DURATION=2.65
# Thick tails hold a lower, broad arc close to the hip. Long arboreal tails
# curl up onto the belly, with a visibly flexible end. Each source is distinct.
CURL={'leopard':107.,'crested':133.,'fat_tail':100.,'gargoyle':132.,'giant':102.}
# Root-preserving movement starts with a very small proximal bend, developing
# into the larger distal curl, measured to each source tail's actual length.
TAIL_RADIUS={'leopard':(11.,31.),'crested':(10.,28.),'fat_tail':(13.,30.),'gargoyle':(10.,29.),'giant':(13.,24.)}
# Source 384px idle stage: original visible right shoulder and foreleg.
PAW={
'leopard':((202,137),[(199,132),(212,133),(218,149),(217,166),(222,175),(222,185),(192,186),(189,179),(192,165),(193,150),(196,138)]),
'crested':((207,135),[(205,129),(215,130),(223,143),(221,161),(225,175),(222,187),(197,188),(192,181),(198,165),(198,153),(201,138)]),
'fat_tail':((205,139),[(201,132),(216,138),(221,154),(218,171),(221,182),(216,186),(193,185),(190,178),(194,159),(195,143)]),
'gargoyle':((209,131),[(204,124),(219,126),(225,142),(224,162),(229,173),(224,184),(198,185),(191,175),(195,157),(196,139)]),
'giant':((214,132),[(210,123),(228,128),(235,153),(233,169),(237,180),(230,185),(205,185),(198,177),(200,160),(203,140)]),
}
# Geometry is in screen x/y (positive y down). Head moves modestly toward
# the tail, staying recognizably front-facing.
LEAN={'leopard':(7.,11.),'crested':(13.,15.),'fat_tail':(8.,10.),'gargoyle':(17.,17.),'giant':(20.,19.)}

def ramp(p,a,b):return smooth((p-a)/max(.0001,b-a))
def pulse(p,a,b,c,d):return ramp(p,a,b)*(1-ramp(p,c,d))

def curl_angle(skin,r,amount):
    locked,span=TAIL_RADIUS[skin]
    # Negative is toward the belly in screen coordinates. Smoothstep gives
    # continuous curvature and zero motion at the buried root.
    return -CURL[skin]*amount*smooth((r-locked)/span)*pi/180.

@lru_cache(maxsize=10)
def neutral(skin,compact=True):
    im=sprite(skin,'idle',0)
    return compact_head(im,skin) if compact else im

@lru_cache(maxsize=10)
def tail_mesh_geometry(bounds,pivot,skin):
    px,py=pivot
    max_r=max(hypot(x-px,y-py) for x in (bounds[0],bounds[2]) for y in (bounds[1],bounds[3]))+7
    l,t,r,b=max(0,int(px-max_r)),max(0,int(py-max_r)),min(SIZE,int(px+max_r+1)),min(SIZE,int(py+max_r+1))
    # The art is only 224 phone/screen points after composition. A 5px
    # mesh is sub-3px native and can be cached per species/socket.
    xs=list(range(l,r,5))+[r];ys=list(range(t,b,5))+[b]
    vertices=[(x-px,y-py,curl_angle(skin,hypot(x-px,y-py),1.)) for y in ys for x in xs]
    n=len(xs)
    faces=[((x-l,y-t,xx-l,yy-t),j*n+i,(j+1)*n+i,(j+1)*n+i+1,j*n+i+1)
           for j,(y,yy) in enumerate(zip(ys,ys[1:])) for i,(x,xx) in enumerate(zip(xs,xs[1:]))]
    return (l,t,r,b),vertices,faces

def transformed_tail(part,pivot,skin,amount):
    px,py=pivot
    bounds=part.getchannel('A').getbbox()
    if bounds is None:return part
    (l,t,r,b),geo,faces=tail_mesh_geometry(bounds,pivot,skin)
    verts=[]
    for dx,dy,a in geo:
        c=cos(a*amount);sn=sin(a*amount)
        verts.append((px+c*dx+sn*dy,py-sn*dx+c*dy))
    mesh=[(box,(*verts[a],*verts[b],*verts[c],*verts[d])) for box,a,b,c,d in faces]
    out=Image.new('RGBA',(SIZE,SIZE))
    out.paste(part.transform((r-l,b-t),Image.Transform.MESH,mesh,Image.Resampling.BILINEAR),(l,t))
    out.alpha_composite(root_patch(part,pivot,8,8))
    return out

@lru_cache(maxsize=10)
def _distal_mask(pivot):
    # Only a 30px socket transition needs the radial calculation; the
    # fully distal area is uniformly opaque. No per-frame Python scanning.
    px,py=pivot;mask=Image.new('L',(SIZE,SIZE),255);m=mask.load()
    for y in range(max(0,py-31),min(SIZE,py+32)):
        for x in range(max(0,px-31),min(SIZE,px+32)):
            m[x,y]=round(255*smooth((hypot(x-px,y-py)-15)/15))
    return mask

def foreground_tail(moved,pivot,amount):
    a=ImageChops.multiply(moved.getchannel('A'),_distal_mask(pivot))
    alpha=smooth(amount/.42)
    if alpha<1:a=a.point(lambda v:round(v*alpha))
    out=moved.copy();out.putalpha(a)
    return out

@lru_cache(maxsize=10)
def source_tail(skin):
    original=sprite(skin,'idle',0)
    return isolated_tail(original,skin,'idle')

@lru_cache(maxsize=100)
def source_body(skin,compact,look_step,blink_step):
    # All operations of eye look/blink and corrected head proportion are
    # reusable static layers. Quantization is limited to these subtle
    # sub-pixel eyelid/gaze changes, not the continuous tail/limb motion.
    original=sprite(skin,'idle',0)
    look=eyeballs(original,skin,'idle',.35*look_step,.42*look_step)
    if blink_step>0:look=eye_patch(look,sprite(skin,'idle',3),skin,'idle',.48*blink_step)
    _,cut,_,_=source_tail(skin)
    body=look.copy();body.putalpha(ImageChops.multiply(look.getchannel('A'),ImageChops.invert(cut)))
    return compact_head(body,skin) if compact else body

@lru_cache(maxsize=100)
def paw_marker(skin,catch):
    pp,poly=PAW[skin]
    marker=Image.new('RGBA',(SIZE,SIZE));marker.putalpha(polygon_mask(tuple(poly)))
    return flexible_patch(marker,poly,pp,-24*catch,dx=1.8*catch,dy=-5.*catch).getchannel('A')

@lru_cache(maxsize=96)
def _jaw_mask(my,catch):
    row=Image.frombytes('L',(1,SIZE),bytes(round(255*smooth((y-my-4)/5)*smooth((catch-.15)/.4)) for y in range(SIZE)))
    return row.resize((SIZE,SIZE),Image.Resampling.NEAREST)

def head_elements(body,skin,compact):
    hp,poly=contour(skin)
    if compact:
        s=HEAD_SCALE[skin]
        poly=tuple((round(hp[0]+(x-hp[0])*s),round(hp[1]+(y-hp[1])*s)) for x,y in poly)
    fixed,head=split_layer(body,poly)
    return hp,fixed,head

def visible_tail_target(layer,mouth,head=None):
    """Find nearest real textured tail pixel below/right of the mouth.
    Tongue contacts only actual tail pixels, never an arbitrary point.
    """
    a=layer.getchannel('A')
    if head is not None:a=ImageChops.multiply(a,ImageChops.invert(head.getchannel('A')))
    mx,my=mouth
    box=a.getbbox()
    if not box:return None
    best=None;dist=1e9
    pix=a.load()
    for y in range(max(box[1],int(my)+3),min(box[3],int(my)+20)):
        for x in range(max(0,box[0],int(mx)-12),min(box[2],int(mx)+25)):
            if pix[x,y]<160:continue
            dd=hypot(x-mx,y-my)
            if dd<dist:dist=dd;best=(x,y)
    return best

@lru_cache(maxsize=160)
def tail_groom(skin,phase,compact=True):
    p=max(0.,min(1.,phase))
    base=neutral(skin,compact)
    if p<=0 or p>=1:return base
    # 0.0–.20s anticipate; curl over .45s; catch around .72s;
    # two small deliberate tongue touches, release and relax.
    curl=pulse(p,.055,.36,.72,.97)
    catch=pulse(p,.20,.42,.70,.90)
    lean=pulse(p,.22,.43,.72,.94)
    lick=max(pulse(p,.43,.49,.53,.58),pulse(p,.60,.64,.68,.72))
    if max(curl,catch,lean,lick)<.001:return base
    # Preserve the original markings and compact the head on the eye-only
    # source. Tail is cut from the untouched original, never from a warped
    # whole sprite (avoids accidentally collecting a stray cheek pixel).
    pivot,cut,protected,part=source_tail(skin)
    body=source_body(skin,compact,round(lean*3)/3,round(lick*3)/3)
    shifted=transformed_tail(part,pivot,skin,curl)
    front_tail=foreground_tail(shifted,pivot,curl)
    # Gently bend ONE local forelimb, leaving its root attached. Its lifted
    # alpha follows exactly the same inverse map, so the gripping paw can
    # overlie the tail without cutting a hole or duplicating toes.
    pp,poly=PAW[skin]
    angle=-24*catch
    body_caught=flexible_patch(body,poly,pp,angle,dx=1.8*catch,dy=-5.*catch)
    paw_mask=paw_marker(skin,round(catch*24)/24)
    paw=body_caught.copy();paw.putalpha(ImageChops.multiply(body_caught.getchannel('A'),paw_mask))
    hp,fixed,head=head_elements(body_caught,skin,compact)
    dx,dy=LEAN[skin];dx*=lean;dy*=lean
    tilt=-6.*lean
    moved_head=rigid(head,tilt,hp,dx,dy)
    mx,my=MOUTH[skin]
    if compact:mx,my=scaled_point((mx,my),hp,HEAD_SCALE[skin])
    a=tilt*pi/180;u,v=mx-hp[0],my-hp[1]
    mx=hp[0]+cos(a)*u+sin(a)*v+dx
    my=hp[1]-sin(a)*u+cos(a)*v+dy
    # Root / body / forward distal tail / gripping paw / head.
    out=shifted.copy();out.alpha_composite(fixed)
    out.alpha_composite(root_patch(body_caught,hp,17,10))
    out.alpha_composite(front_tail)
    out.alpha_composite(paw)
    out.alpha_composite(moved_head)
    # At the hold, the tip rises to the muzzle. Only the lower jaw may be
    # occluded by the lifted tail (never the eyes, nose, or rest of face).
    # This depth ordering matches the real animal bringing a tail to its mouth.
    over=front_tail.copy()
    over.putalpha(ImageChops.multiply(front_tail.getchannel('A'),_jaw_mask(round(my*2)/2,round(catch*24)/24)))
    out.alpha_composite(over);out.alpha_composite(paw)
    target=visible_tail_target(over,(mx,my),None) if lick>.01 else None
    if target is not None:
        tx,ty=target;dist=hypot(tx-mx,ty-my)
        if dist<21:
            angle=degrees(atan2(tx-mx,ty-my))
            out=mouth_tongue(out,mx,my,max(3.,dist-1)*lick,angle)
    return out
