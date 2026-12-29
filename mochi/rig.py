"""Pose rig for Mochi's original sprite artwork.
Rigid, separate head, eyes, paws and tail layers; no whole-body stretching.
Coordinates in the common unrotated 384px RGBA stage.
"""
from functools import lru_cache
from math import sin,cos,pi,hypot,exp
from PIL import Image,ImageDraw,ImageFilter,ImageChops
from .skins import family
SIZE=384

def clamp(x,a=0,b=1): return max(a,min(b,x))
def smooth(x):
    x=clamp(x);return x*x*(3-2*x)

def blink_amount(t):
    # Asymmetric blink (quick close, hold, slower open) on irregular intervals.
    intervals=(3.55,4.8,2.95,5.6)
    t=t%sum(intervals)
    for n in intervals:
        if t<n:
            z=n-t
            if z>.23:return 0.
            if z>.15:return smooth((.23-z)/.08)
            if z>.09:return 1.
            return smooth(z/.09)
        t-=n
    return 0.

EYES={
 ('leopard','idle'):((139,92),(205,92)),
 ('crested','idle'):((146,82),(214,82)),
 ('leopard','keyboard'):((145,81),(213,81)),
 ('crested','keyboard'):((149,79),(214,79)),
 ('gargoyle','idle'):((145,72),(212,72)),
 ('gargoyle','keyboard'):((149,70),(214,70)),
 ('fat_tail','idle'):((139,94),(203,94)),
 ('fat_tail','keyboard'):((146,83),(211,83)),
 ('giant','idle'):((146,78),(222,78)),
 ('giant','keyboard'):((150,72),(218,72)),
}
@lru_cache(maxsize=44)
def _lid_mask(r,bottom):
    mask=Image.new('L',(2*r,2*r));d=ImageDraw.Draw(mask)
    d.ellipse((1,1,2*r-2,2*r-2),fill=255)
    if bottom<2*r:d.rectangle((0,bottom,2*r,2*r),fill=0)
    return mask.filter(ImageFilter.GaussianBlur(1.5))

@lru_cache(maxsize=8)
def _arm_mask(size):
    mask=Image.new('L',size);d=ImageDraw.Draw(mask)
    d.rounded_rectangle((2,2,size[0]-3,size[1]-3),radius=10,fill=255)
    return mask.filter(ImageFilter.GaussianBlur(2.5))

@lru_cache(maxsize=8)
def _eyeball_mask(size):
    mask=Image.new('L',size)
    ImageDraw.Draw(mask).ellipse((3,4,size[0]-4,size[1]-4),fill=255)
    return mask.filter(ImageFilter.GaussianBlur(2))

def eye_patch(base,closed,skin,state,amount,eye=None):
    """Use only eyelid pixels from the original closed-eye frame.
    Other pixels stay identical: no head bob or nod to blink."""
    if amount<.07:return base
    out=base.copy()
    for n,(cx,cy) in enumerate(EYES.get((skin,state),EYES[(family(skin),state)])):
        if eye is not None and n!=eye:continue
        r=21;box=(cx-r,cy-r,cx+r,cy+r)
        layer=closed.crop(box)
        # Reveal the lid across the eye from top to bottom.
        bottom=round(2*r*clamp(amount+.12))
        mask=_lid_mask(r,bottom)
        out.paste(layer,(cx-r,cy-r),mask)
    return out

def arms(base,raised,skin,tap,amount):
    """Ease the local raised paw patch, without changing face or keyboard."""
    if amount<.015:return base
    cx=145 if tap%2==0 else 212
    if family(skin)=='crested':cx+=5
    box=(cx-26,110,cx+26,181)
    patch=raised.crop(box)
    mask=_arm_mask(patch.size).point(lambda a:round(a*clamp(amount)))
    out=base.copy();out.paste(patch,(box[0],box[1]),mask)
    # Only the lifted paw, not the keyboard or head, is replaced.
    return out

# Each front-facing artwork has its own traced tail boundary. The polygons
# run just behind the cheek and hind leg (the foreground silhouette), then
# around the outside of the tail. All other sprite pixels remain untouched.
# These are SOURCE-space outlines, not a deformation field for the body.
# The first point tuple is the buried proximal socket, not the distal tip.
TAILS={
 ('leopard','idle'):((239,148),[(236,86),(301,83),(301,171),(246,169),(245,161),(242,151),(238,143),(233,137),(231,132),(225,128),(233,120),(239,110),(237,101)]),
 ('leopard','keyboard'):((240,143),[(245,83),(301,81),(301,167),(248,167),(246,155),(243,145),(238,137),(234,130),(230,124),(227,120),(235,114),(241,106),(245,95)]),
 ('crested','idle'):((243,147),[(250,97),(300,89),(300,166),(244,164),(244,155),(241,145),(236,139),(230,135),(238,133),(247,133)]),
 ('crested','keyboard'):((242,137),[(250,90),(300,83),(300,156),(244,154),(244,145),(240,137),(235,132),(229,127),(239,125),(249,124)]),
 ('fat_tail','idle'):((235,151),[(236,96),(302,92),(302,174),(246,170),(245,165),(241,162),(236,158),(234,148),(229,139),(223,132),(229,125),(233,120),(236,114),(237,108),(236,101)]),
 ('fat_tail','keyboard'):((241,143),[(245,93),(303,90),(303,164),(248,163),(246,158),(244,150),(240,140),(235,133),(232,127),(230,123),(241,115),(245,108)]),
 ('gargoyle','idle'):((242,148),[(243,89),(302,86),(302,164),(244,162),(244,154),(242,144),(239,137),(233,131),(240,129)]),
 ('gargoyle','keyboard'):((242,142),[(245,86),(302,82),(302,155),(245,154),(244,147),(241,138),(238,132),(232,126),(241,124)]),
 ('giant','idle'):((251,151),[(247,107),(308,100),(308,175),(260,171),(257,165),(258,155),(256,145),(252,135),(246,129),(247,120),(246,113)]),
 ('giant','keyboard'):((248,137),[(242,98),(309,91),(309,163),(257,161),(255,153),(253,145),(251,134),(247,125),(244,119),(242,113)]),
 # Legacy whole-pose walk sprite; actual locomotion uses the independent
 # side/dorsal bones. Its near-hip socket is on the opposite side.
 ('leopard','walk'):((143,145),[(83,77),(141,77),(142,112),(152,122),(151,134),(143,145),(140,164),(83,169)]),
 ('crested','walk'):((142,145),[(83,91),(147,91),(149,115),(151,126),(149,139),(144,153),(137,165),(82,165)]),
 ('fat_tail','walk'):((146,144),[(85,99),(144,98),(151,111),(156,121),(148,131),(142,143),(137,163),(85,168)]),
 ('gargoyle','walk'):((145,142),[(82,78),(146,78),(146,119),(154,127),(149,141),(143,151),(135,164),(82,160)]),
 ('giant','walk'):((145,142),[(82,78),(145,78),(146,117),(154,124),(148,135),(141,151),(138,161),(82,165)]),
}
# Slender arboreal species can curl their very free distal tail more, while
# the thick fat-tail and giant tails perform shorter, weightier movements.
TAIL_MOTION={
 'leopard':(16.,20.,22.,35.),'crested':(17.,21.,20.,36.),
 'fat_tail':(12.,14.,22.,33.),'gargoyle':(17.,21.,22.,36.),
 'giant':(11.,13.,28.,37.),
}

HEADS={
 ('leopard','idle'):((176,135),[(80,27),(231,27),(239,75),(238,106),(232,119),(224,130),(207,136),(187,141),(159,141),(140,138),(119,129),(109,117),(100,103),(98,74)]),
 ('crested','idle'):((177,130),[(88,7),(250,9),(257,60),(254,92),(245,110),(232,122),(212,130),(190,134),(168,134),(145,129),(123,120),(106,106),(96,88)]),
 ('leopard','keyboard'):((179,124),[(90,17),(240,17),(245,77),(243,103),(228,118),(210,125),(188,130),(161,130),(140,125),(120,115),(110,102),(100,72)]),
 ('crested','keyboard'):((178,121),[(90,5),(249,6),(255,67),(249,94),(236,110),(216,119),(190,126),(165,126),(143,123),(124,114),(111,104),(101,90)]),
}
PAWS={
 'leopard':(((148,151),[(136,151),(155,151),(161,169),(165,187),(158,196),(129,196),(128,182),(132,165)]),
            ((203,151),[(192,151),(214,151),(218,164),(223,185),(219,196),(188,196),(187,181),(193,165)])),
 'crested':(((148,151),[(135,151),(158,151),(164,173),(166,193),(125,193),(125,178),(133,162)]),
            ((201,148),[(189,149),(213,149),(217,169),(224,194),(183,194),(183,176),(190,159)])),
}
@lru_cache(maxsize=64)
def polygon_mask(poly,soft=0):
    im=Image.new('L',(SIZE,SIZE));ImageDraw.Draw(im).polygon(poly,fill=255)
    return im.filter(ImageFilter.GaussianBlur(soft)) if soft else im

@lru_cache(maxsize=64)
def overlap_mask(poly):
    return polygon_mask(poly).filter(ImageFilter.MaxFilter(5))

def split_layer(im,poly):
    # The detached layer extends two pixels underneath its fixed joint.
    mask=polygon_mask(tuple(poly))
    overlap=overlap_mask(tuple(poly))
    alpha=im.getchannel('A')
    part=im.copy();part.putalpha(ImageChops.multiply(alpha,overlap))
    fixed=im.copy();fixed.putalpha(ImageChops.multiply(alpha,ImageChops.invert(mask)))
    return fixed,part

def rigid(part,angle,pivot,dx=0,dy=0):
    # Rotate only the alpha-bearing ROI rather than a 384x384 blank canvas.
    # This dramatically reduces per-frame interpolation cost.
    angle=round(angle,1);dx=round(dx);dy=round(dy)
    if abs(angle)<=.05 and not dx and not dy:return part
    bounds=part.getchannel('A').getbbox()
    if bounds is None:return part
    from math import hypot,ceil
    x,y=pivot
    radius=ceil(max(hypot(px-x,py-y) for px,py in ((bounds[0],bounds[1]),(bounds[0],bounds[3]),(bounds[2],bounds[1]),(bounds[2],bounds[3]))))
    pad=ceil(radius*abs(angle)*pi/180)+max(abs(dx),abs(dy))+3
    l=max(0,min(bounds[0],round(x))-pad);t=max(0,min(bounds[1],round(y))-pad)
    r=min(SIZE,max(bounds[2],round(x))+pad);b=min(SIZE,max(bounds[3],round(y))+pad)
    roi=part.crop((l,t,r,b))
    if abs(angle)>.05:roi=roi.rotate(angle,Image.Resampling.BILINEAR,center=(x-l,y-t),expand=False)
    out=Image.new('RGBA',part.size);out.alpha_composite(roi,(l+dx,t+dy));return out

@lru_cache(maxsize=32)
def root_mask(pivot,rx,ry):
    x,y=pivot
    mask=Image.new('L',(SIZE,SIZE))
    ImageDraw.Draw(mask).ellipse((x-rx,y-ry,x+rx,y+ry),fill=255)
    return mask.filter(ImageFilter.GaussianBlur(2.4))
def root_patch(im,pivot,rx,ry):
    mask=root_mask(pivot,rx,ry)
    patch=im.copy();patch.putalpha(ImageChops.multiply(im.getchannel('A'),mask))
    return patch

@lru_cache(maxsize=96)
def flexible_mask(poly,softness):
    mask=polygon_mask(poly).filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(softness))
    return mask,mask.getbbox()

@lru_cache(maxsize=64)
def _flex_geometry(poly,pivot,tail):
    softness=9 if tail else 7
    mask,b=flexible_mask(poly,softness);pixels=mask.load();px,py=pivot
    l=max(0,b[0]-10);t=max(0,b[1]-10);r=min(SIZE,b[2]+10);bottom=min(SIZE,b[3]+10)
    if tail and pivot[0]>200:l=max(l,223)
    xs=list(range(l,r,6))+[r];ys=list(range(t,bottom,6))+[bottom]
    vertices=[]
    for y in ys:
        for x in xs:
            w=pixels[min(SIZE-1,x),min(SIZE-1,y)]/255.
            dist=hypot(x-px,y-py)
            w*=smooth(dist/(30. if tail else 15.))
            vertices.append((x-px,y-py,w,smooth((dist-22)/36) if tail else 0.))
    cols=len(xs)
    faces=[((x-l,y-t,xx-l,yy-t),j*cols+i,(j+1)*cols+i,(j+1)*cols+i+1,j*cols+i+1)
           for j,(y,yy) in enumerate(zip(ys,ys[1:])) for i,(x,xx) in enumerate(zip(xs,xs[1:]))]
    return (l,t,r,bottom),vertices,faces

def flexible_patch(base,poly,pivot,angle,dx=0.,dy=0.,tip=0.,tail=False):
    """A local inverse mesh across the intact artwork. The joint stays
    anchored, displacement tapers before it reaches the adjacent skin.
    No cutout, replacement pixels, or detached rotating sticker."""
    (l,t,r,bottom),geometry,faces=_flex_geometry(tuple(poly),pivot,tail)
    px,py=pivot
    verts=[]
    for x,y,w,distal in geometry:
        rad=(angle*w+tip*24*distal*w if tail else angle*w)*pi/180
        sx=x-dx*w;sy=y-dy*w
        c=cos(rad);sn=sin(rad)
        verts.append((px+c*sx+sn*sy,py-sn*sx+c*sy))
    mesh=[(box,(*verts[i],*verts[j],*verts[k],*verts[m])) for box,i,j,k,m in faces]
    patch=base.transform((r-l,bottom-t),Image.Transform.MESH,mesh,Image.Resampling.BILINEAR)
    result=base.copy();result.paste(patch,(l,t));return result

def connected_tail_cut(alpha_bytes,poly,side):
    # The flood fill only sees the traced tail, never the rest of the
    # sprite. Keying on face/paw alpha invalidated an expensive mask
    # every mouse/keyboard frame; crop to the actual traced support.
    alpha=Image.frombytes('L',(SIZE,SIZE),alpha_bytes)
    mask=polygon_mask(poly);box=mask.getbbox()
    if box is None:return mask
    local=ImageChops.multiply(mask.crop(box),alpha.crop(box))
    return _connected_tail_cut(local.tobytes(),poly,side,box)

@lru_cache(maxsize=96)
def _connected_tail_cut(local_bytes,poly,side,box):
    """Exclude tiny adjacent cheek/crest scraps from a traced cutout.
    The outermost substantial interior of the tail is the flood-fill seed,
    so an isolated antialiased sliver of an ear can never be animated.
    Keep one pixel of antialiased edge around the filled component.
    """
    candidate=polygon_mask(poly)
    # Every morphology kernel has radius <=4. Pad to a real transparent
    # margin before flooding/filtering; this is exactly equivalent to the
    # old 384-square image because all other candidate pixels are zero.
    lx,ty,rx,by=box
    region=(max(0,lx-5),max(0,ty-5),min(SIZE,rx+5),min(SIZE,by+5))
    local=Image.new('L',(region[2]-region[0],region[3]-region[1]))
    local.paste(Image.frombytes('L',(rx-lx,by-ty),local_bytes),(lx-region[0],ty-region[1]))
    hard=local.point(lambda a:255 if a>=48 else 0)
    interior=hard.filter(ImageFilter.MinFilter(3))
    box=interior.getbbox() or hard.getbbox()
    if box is None:return candidate
    l,t,r,b=box
    # Scan the furthest exterior column first. Pick its most centered
    # interior pixel (two adjacent opaque pixels by construction).
    scan=range(l,r) if side<0 else range(r-1,l-1,-1)
    mask=interior if interior.getbbox() else hard
    pix=mask.load();seed=None
    for x in scan:
        ys=[y for y in range(t,b) if pix[x,y]]
        if ys:
            seed=(x,min(ys,key=lambda y:abs(y-(t+b)/2)));break
    if seed is None:return candidate
    ImageDraw.floodfill(hard,seed,127)
    chosen=hard.point(lambda a:255 if a==127 else 0).filter(ImageFilter.MaxFilter(9))
    other=hard.point(lambda a:255 if a==255 else 0).filter(ImageFilter.MaxFilter(3))
    cut=Image.new('L',(SIZE,SIZE))
    patch=ImageChops.multiply(candidate.crop(region),ImageChops.multiply(chosen,ImageChops.invert(other)))
    cut.paste(patch,region[:2])
    return cut

def isolated_tail(base,skin,state):
    """Split the original sprite into a FREE tail and an unchanged body.
    The second mask identifies every protected body pixel, including its
    antialiased silhouette. No original head/torso/paw pixels are sampled
    by the tail-movement transform.
    """
    pivot,poly=TAILS[(skin,state)]
    alpha=base.getchannel('A')
    cut=connected_tail_cut(alpha.tobytes(),tuple(poly),-1 if state=='walk' else 1)
    tail=base.copy()
    tail.putalpha(ImageChops.multiply(alpha,cut))
    body=ImageChops.multiply(ImageChops.invert(cut),alpha.point(lambda v:255 if v else 0))
    return pivot,cut,body,tail

@lru_cache(maxsize=32)
def _tail_mesh_geometry(bounds,pivot,motion,state):
    wag_deg,tip_deg,locked,from_tip=motion
    px,py=pivot
    # A rotated curved tip can leave the original bounding box on either side.
    # Enclose the full radial support, not a fixed x cutoff or guessed margin.
    radius=max(hypot(x-px,y-py) for x in (bounds[0],bounds[2]) for y in (bounds[1],bounds[3]))+4
    l=max(0,int(px-radius));t=max(0,int(py-radius))
    r=min(SIZE,int(px+radius+1));b=min(SIZE,int(py+radius+1))
    xs=list(range(l,r,4))+[r];ys=list(range(t,b,4))+[b]
    vertices=[]
    for y in ys:
        for x in xs:
            dx=x-px;dy=y-py;dist=hypot(dx,dy)
            vertices.append((dx,dy,smooth((dist-locked)/31.),smooth((dist-from_tip)/28.)))
    cols=len(xs)
    faces=[((x-l,y-t,xx-l,yy-t),j*cols+i,(j+1)*cols+i,(j+1)*cols+i+1,j*cols+i+1)
           for j,(y,yy) in enumerate(zip(ys,ys[1:])) for i,(x,xx) in enumerate(zip(xs,xs[1:]))]
    return (l,t,r,b),vertices,faces

@lru_cache(maxsize=20)
def _locked_tail_mask(pivot,locked):
    return root_mask(pivot,round(locked),round(locked)).point(lambda v:255 if v>235 else 0)

def bend_isolated_tail(part,pivot,swing,tip,motion,state):
    """One inverse, continuous radial mesh on a *transparent tail layer*.
    A radius around the hip is locked to its original coordinates. More
    distal pixels twist through two independent joint controls: proximal
    wag and distal curl. Since radius is invariant under rotation, the
    inverse field is continuous and never translates the hidden socket.
    """
    from math import floor,ceil
    wag_deg,tip_deg,locked,from_tip=motion
    bounds=part.getchannel('A').getbbox()
    if bounds is None:return part
    px,py=pivot
    (l,t,r,b),geometry,faces=_tail_mesh_geometry(bounds,pivot,motion,state)
    verts=[]
    for dx,dy,wag,distal in geometry:
        angle=(-wag_deg*swing*wag+tip_deg*tip*distal)*pi/180.
        c=cos(angle);sn=sin(angle)
        verts.append((px+c*dx+sn*dy,py-sn*dx+c*dy))
    mesh=[(box,(*verts[i],*verts[j],*verts[k],*verts[m])) for box,i,j,k,m in faces]
    patch=part.transform((r-l,b-t),Image.Transform.MESH,mesh,Image.Resampling.BILINEAR)
    moved=Image.new('RGBA',part.size);moved.paste(patch,(l,t))
    # The little root disk is an exact original underlap. Retaining it
    # avoids pinholes where antialiasing would otherwise soften the seam.
    locked_mask=_locked_tail_mask(pivot,locked)
    moved.paste(part,mask=locked_mask)
    return moved

def tail_layer(base,skin,state,swing,tip=0.):
    """Composite the isolated animated tail BEHIND the original body.
    Unlike the old whole-image mesh, nothing outside the traced tail can
    stretch, smear, rotate or be replaced. This includes the paws and face.
    A zero input returns the exact authored whole image.
    """
    if max(abs(swing),abs(tip))<.015:return base
    if (skin,state) not in TAILS:return base
    pivot,cut,protected,part=isolated_tail(base,skin,state)
    moved=bend_isolated_tail(part,pivot,clamp(swing,-1,1),clamp(tip,-1,1),TAIL_MOTION[skin],state)
    # Clear the old tail and insert the new one; everything elsewhere keeps
    # the source bytes. Where it overlaps the foreground, restore the
    # original source pixel (not an alpha-blended or resampled version).
    changed=ImageChops.lighter(cut,moved.getchannel('A').point(lambda a:255 if a else 0))
    out=base.copy();out.paste(moved,mask=changed);out.paste(base,mask=protected)
    return out

def eyeballs(base,skin,state,lx,ly):
    if max(abs(lx),abs(ly))<.10:return base
    out=base.copy()
    for cx,cy in EYES.get((skin,state),EYES[(family(skin),state)]):
        r=15;box=(cx-r,cy-r,cx+r,cy+r)
        old=base.crop(box)
        shifted=old.transform(old.size,Image.Transform.AFFINE,(1,0,-2.8*lx,0,1,-2.0*ly),Image.Resampling.BICUBIC)
        mask=_eyeball_mask(old.size)
        out.paste(shifted,(cx-r,cy-r),mask)
    return out

def head_layer(base,skin,state,lx,ly,lean=0.):
    if max(abs(lx),abs(ly),abs(lean))<.04:return base
    pivot,poly=HEADS[(family(skin),state)]
    return flexible_patch(base,poly,pivot,5*lx,dx=2.1*lx,dy=1.5*ly+lean)

def paw_layer(base,skin,lx,ly,reach):
    if reach<.06:return base
    i=0 if lx<0 else 1
    pivot,poly=PAWS[family(skin)][i]
    angle=(7+3*abs(lx))*reach*(1 if i==0 else -1)
    return flexible_patch(base,poly,pivot,angle,dx=lx*reach,dy=-1.5*reach)

def deform(base,skin,state,tail,look_x,look_y,crouch=0.,breath=0.,lunge=0.):
    """Backward compatible interface. Internally: rigid separated layers."""
    if state=='walk':return tail_layer(base,skin,state,tail)
    im=tail_layer(base,skin,state,tail)
    im=eyeballs(im,skin,state,look_x,look_y)
    return head_layer(im,skin,state,look_x,look_y,crouch*2-lunge*2)

def wave_paw(base,skin,phase):
    """Wave the authored raised paw around its real joint, independently of the
    head. The new pose has room to swing without distorting the face."""
    if family(skin)=='leopard':
        pivot=(209,139);poly=[(207,113),(229,110),(234,124),(231,136),(218,142),(204,139),(201,129)]
    else:
        pivot=(142,136);poly=[(108,109),(127,106),(142,115),(148,128),(144,143),(132,146),(117,141),(106,125)]
    swing=sin(phase*6*pi)*11*smooth((phase-.15)/.10)*smooth((.84-phase)/.14)
    return flexible_patch(base,poly,pivot,-swing)
