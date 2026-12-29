"""Dorsal gecko climbing puppet. Flexible spine, independent head/hip/tail,
diagonal stance and toe peel. Original artwork; no full-frame cycling.
"""
from pathlib import Path
from functools import lru_cache
from math import sin,cos,pi,floor,ceil,atan2,hypot,tanh
from PIL import Image,ImageOps,ImageChops,ImageDraw,ImageFilter
from .skins import family
from .puppet import put,projected_bone,crawl_girth,knee,anchor,clamp,smooth
ASSETS=Path(__file__).parent/'assets';SIZE=384

@lru_cache(maxsize=48)
def part(skin,name,left=False):
    im=Image.open(ASSETS/skin/'crawler'/(name+'.png')).convert('RGBA')
    return ImageOps.mirror(im) if left else im

def vec(p,angle,origin=(192,192)):
    x,y=p[0]-origin[0],p[1]-origin[1]
    return (origin[0]+cos(angle)*x-sin(angle)*y,origin[1]+sin(angle)*x+cos(angle)*y)

def split_at(im,frac=.5,overlap=4):
    """Two overlapping pieces of one original texture, no stretching."""
    y=round(im.height*frac);alpha=im.getchannel('A')
    a=im.copy();m=Image.new('L',im.size,255);m.paste(0,(0,min(im.height,y+overlap),im.width,im.height));a.putalpha(ImageChops.multiply(alpha,m))
    b=im.copy();m=Image.new('L',im.size,0);m.paste(255,(0,max(0,y-overlap),im.width,im.height));b.putalpha(ImageChops.multiply(alpha,m))
    return a,b

@lru_cache(maxsize=20)
def pieces(skin,name,left=False,frac=.5):
    return split_at(part(skin,name,left),frac=frac,overlap=4 if name.endswith('_lower') else 5)

def crawl_foot(phase,motion,run,neutral,side):
    """Opposite front/hind pairs anchor flat while the other pair swings.
    During stance, forward longitudinal body travel is subtracted exactly
    from the local foot displacement (head points up)."""
    duty=.69-.23*run
    cycle=(24.+10.*run)*(384/224)
    stride=cycle*duty*motion
    p=phase%1;nx,ny=neutral
    if p<duty:
        return (nx,ny+stride*(p/duty-.5)),0.
    u=(p-duty)/(1-duty)
    # toe first lifts, then reaches forward, then adheres to the screen
    foot=(nx+side*(5+4*run)*motion*sin(pi*u),ny+stride*(.5-smooth(u)))
    peel=sin(pi*u)**1.25
    return foot,peel

def limb(canvas,skin,kind,left,hip,foot,peel):
    # Sprawling elbows/knees, rather than hanging mammalian side-view feet.
    # IK joint lengths and overlapping fabric joints stay rigid.
    side=-1 if left else 1
    sign=(-side if kind=='front' else side)
    L1,L2=(21.,21.) if kind=='front' else (22.,21.)
    joint,end=knee(hip,foot,L1,L2,sign)
    up=part(skin,kind+'_upper',left)
    lo, paw=pieces(skin,kind+'_lower',left,frac=.64)
    # Render the shank and toes around a shared overlapping ankle, so
    # the paw does not shrink or grow along with the projected forearm.
    if kind=='hind' and family(skin)=='crested':
        upper_a,upper_b=(.55,.19),(.36,.80)
    elif kind=='hind':
        upper_a,upper_b=(.43,.19),(.64,.80)
    else:
        upper_a,upper_b=(.27,.19),(.72,.80)
    lower_a,ankle=(.27,.17),(.56,.65)
    if left:
        upper_a=(1-upper_a[0],upper_a[1]);upper_b=(1-upper_b[0],upper_b[1])
        lower_a=(1-lower_a[0],lower_a[1]);ankle=(1-ankle[0],ankle[1])
    # Shank overlaps the upper thigh. Fade only the internal overlap,
    # never the exposed silhouette.
    lower=Image.new('RGBA',canvas.size);upper=Image.new('RGBA',canvas.size)
    projected_bone(lower,lo,lower_a,ankle,joint,end,crawl_girth(kind,lower=True))
    projected_bone(upper,up,upper_a,upper_b,hip,joint,crawl_girth(kind))
    sa=anchor(lo,lower_a);sb=anchor(lo,ankle)
    pitch=atan2(end[1]-joint[1],end[0]-joint[0])-atan2(sb[1]-sa[1],sb[0]-sa[0])
    toe_layer=Image.new('RGBA',canvas.size)
    put(toe_layer,paw,anchor(paw,ankle),end,pitch,scale=.90)
    blend_joint(lower,toe_layer,end,7)
    canvas.alpha_composite(lower)
    blend_joint(canvas,upper,joint,10)


def centerline(length,angle_fn,origin,midpoint=True):
    """Integrate a flexible vertical spine. No rigid change at the midbody."""
    n=max(2,length);angles=[angle_fn(i/n) for i in range(n+1)]
    points=[None]*(n+1)
    mid=n//2 if midpoint else 0;points[mid]=origin
    for i in range(mid+1,n+1):
        a=(angles[i-1]+angles[i])*.5;p=points[i-1]
        points[i]=(p[0]-sin(a),p[1]+cos(a))
    for i in range(mid-1,-1,-1):
        a=(angles[i]+angles[i+1])*.5;p=points[i+1]
        points[i]=(p[0]+sin(a),p[1]-cos(a))
    return points,angles

def offset(point,a,dx,dy=0.):
    return (point[0]+dx*cos(a)-dy*sin(a),point[1]+dx*sin(a)+dy*cos(a))

def blend_joint(canvas,layer,joint,radius):
    """Soft internal overlap, preserving opaque silhouette where parts do
    not overlap. An exposed cutout must not turn transparent."""
    x,y=joint;r=radius
    box=(max(0,floor(x-r)),max(0,floor(y-r)),min(SIZE,ceil(x+r)),min(SIZE,ceil(y+r)))
    if box[0]>=box[2] or box[1]>=box[3]:canvas.alpha_composite(layer);return
    patch=layer.crop(box);under=canvas.crop(box)
    a=patch.getchannel('A');b=under.getchannel('A')
    # Crossfade only inside the actual joint, with a smooth radial falloff.
    mask=Image.new('L',patch.size)
    vals=[]
    for yy in range(box[1],box[3]):
        for xx in range(box[0],box[2]):
            vals.append(round(145*smooth(1-hypot(xx-x,yy-y)/r)))
    mask.putdata(vals)
    reduction=ImageChops.multiply(mask,b.point(lambda q:255 if q>220 else 0))
    a=ImageChops.multiply(a,ImageChops.invert(reduction))
    patch.putalpha(a);layer=layer.copy();layer.paste(patch,box[:2])
    canvas.alpha_composite(layer)

def render_ribbon(canvas,skin,name,points,angles,source_x=None):
    """A continuous inverse texture map. Each output scanline samples the
    same unbroken source texture, not overlapping rigid six-pixel strips.
    Interpolate the inverse local frame along the centerline; no cut edges."""
    im=part(skin,name);n=len(points)-1
    sx=im.width/2 if source_x is None else source_x
    # Extend tangent beyond end caps for exact antialiased edges.
    pad=max(sx,im.width-sx)+3
    l=max(0,floor(min(p[0] for p in points)-pad));r=min(SIZE,ceil(max(p[0] for p in points)+pad))
    t=max(0,floor(min(p[1] for p in points)-pad));b=min(SIZE,ceil(max(p[1] for p in points)+pad))
    if l>=r or t>=b:return
    from bisect import bisect_right
    ys=[p[1] for p in points]
    def row(y,x):
        i=max(0,min(n-1,bisect_right(ys,y)-1))
        f=(y-ys[i])/max(.001,ys[i+1]-ys[i])
        j=clamp(f);a=angles[i]+(angles[i+1]-angles[i])*j
        px=points[i][0]+(points[i+1][0]-points[i][0])*f
        dx=x-px
        # Source coordinate along the local normal and tangent.
        return sx+dx*cos(a),i+f-dx*sin(a)
    mesh=[]
    for yy in range(t,b):
        mesh.append(((0,yy-t,r-l,yy-t+1),(*row(yy,l),*row(yy+1,l),*row(yy+1,r),*row(yy,r))))
    patch=im.transform((r-l,b-t),Image.Transform.MESH,mesh,Image.Resampling.BILINEAR)
    canvas.alpha_composite(patch,(l,t))

@lru_cache(maxsize=16)
def dorsal_head(skin,blink):
    """Eye-only change on the lateral sides of the top-down head.
    Keep muzzle, skull and neck fixed while the eyes close."""
    opened=part(skin,'head')
    if blink<.12:return opened
    closed=part(skin,'head_closed')
    assert opened.size==closed.size
    w,h=opened.size
    mask=Image.new('L',opened.size)
    d=ImageDraw.Draw(mask)
    y0,y1=round(h*.20),round(h*.55)
    d.rounded_rectangle((0,y0,round(w*.30),y1),radius=3,fill=255)
    d.rounded_rectangle((round(w*.70),y0,w-1,y1),radius=3,fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(1))
    closed=Image.blend(opened,closed,clamp(blink))
    return Image.composite(closed,opened,mask)

@lru_cache(maxsize=192)
def draw_crawler(skin,phase,motion,tail,blink,front,rear,look,tip=0.):
    gain=clamp(motion*1.35);run=clamp(motion-1.)
    wave=sin(phase*2*pi)*.12*gain
    fa=front*pi/180*.8+wave;ra=rear*pi/180*.82-wave
    img=Image.new('RGBA',(SIZE,SIZE))
    body=part(skin,'torso')
    # Smooth Hermite-like bend from front shoulders through back hips.
    def body_angle(t):
        return fa*smooth(1-2*t) if t<.5 else ra*smooth(2*t-1)
    spine,angles=centerline(body.height,body_angle,(192,192))
    root_i=body.height-18
    tail_root=spine[root_i];base=angles[root_i];tailim=part(skin,'tail')
    def tail_angle(t):
        # Root stays in the hip socket. A delayed bend travels toward
        # the free tip; the tip can curl or flick without moving the torso.
        flexible=smooth(t)
        ripple=sin(2*pi*phase-3.0*t)*.16*gain*smooth(t)
        angle=base+(tail*.64-wave*.5+rear*pi/180*.12)*flexible+ripple+tip*.42*smooth((t-.40)/.60)
        # The ribbon inverse map is single-valued along y. An almost
        # horizontal/reversed tangent at a strong turn folds the old mesh
        # and leaves a detached thin tail fragment. Ease into a bounded
        # bend, preserving the buried root and ordinary mild motion.
        if abs(angle)>.78:
            angle=(1 if angle>0 else -1)*(.78+.36*tanh((abs(angle)-.78)/.36))
        return angle
    tailspine,tailangles=centerline(tailim.height,tail_angle,tail_root,False)
    render_ribbon(img,skin,'tail',tailspine,tailangles,source_x=tailim.width*(.50 if skin in ('fat_tail','giant') else .43 if family(skin)=='leopard' else .37))
    # Diagonal stance pairs. Feet spread on either side while the two hips
    # move with their own local pivot on the continuous spine.
    for left,kind,phaseoff in ((True,'front',0.),(False,'hind',0.),(False,'front',.50),(True,'hind',.50)):
        side=-1 if left else 1;frontleg=kind=='front'
        i=round(body.height*(.25 if frontleg else .79));a=angles[i]
        hip=offset(spine[i],a,side*(13 if frontleg else 15))
        neutral=(192+side*(47 if frontleg else 49),159 if frontleg else 226)
        target,peel=crawl_foot(phase+phaseoff,gain,run,neutral,side)
        target=vec(target,a*.23)
        limb(img,skin,kind,left,hip,target,peel)
    trunk=Image.new('RGBA',(SIZE,SIZE))
    render_ribbon(trunk,skin,'torso',spine,angles)
    blend_joint(img,trunk,spine[body.height-4],9)
    head=dorsal_head(skin,round(blink*5)/5)
    # overlap neck by six pixels so the muzzle doesn't detach at a corner
    neck_i=16;neck=spine[neck_i]
    head_layer=Image.new('RGBA',(SIZE,SIZE))
    put(head_layer,head,anchor(head,(.5,.88)),neck,angles[neck_i]+front*pi/180*.12+look*.025)
    blend_joint(img,head_layer,neck,17)
    return img
