"""Articulated gecko: continuous joint transforms and planted-foot IK.
No whole-body walk/run sprite sequence, no mesh stretching. Each piece is the
original separate artwork, rotated at its own joint; projected limb length
changes independently of its fixed thickness.
"""
from pathlib import Path
from functools import lru_cache
from math import sin, cos, pi, hypot, atan2, sqrt, floor, ceil
from PIL import Image,ImageEnhance,ImageChops,ImageDraw,ImageFilter
ASSETS=Path(__file__).parent/'assets'
SIZE=384
def clamp(x,a=0.,b=1.):return max(a,min(b,x))
def smooth(x):x=clamp(x);return x*x*(3-2*x)
@lru_cache(maxsize=40)
def part(skin,name,far=False):
    im=Image.open(ASSETS/skin/'puppet'/(name+'.png')).convert('RGBA')
    if far:im=ImageEnhance.Brightness(im).enhance(.83)
    return im
def anchor(im,frac):return (im.width*frac[0],im.height*frac[1])

def put(canvas,im,source,target,angle=0.,scale=1.):
    """Affine rigid/uniformly scaled local piece around a socket. Only the
    transformed tight rectangle is rendered; no full-canvas interpolation."""
    c=cos(angle);s=sin(angle);sx,sy=source;tx,ty=target
    corners=[(tx+scale*(c*(x-sx)-s*(y-sy)),ty+scale*(s*(x-sx)+c*(y-sy))) for x,y in ((0,0),(im.width,0),(0,im.height),(im.width,im.height))]
    l=max(0,floor(min(q[0] for q in corners))-1);r=min(SIZE,ceil(max(q[0] for q in corners))+1)
    t=max(0,floor(min(q[1] for q in corners))-1);b=min(SIZE,ceil(max(q[1] for q in corners))+1)
    if r<=l or b<=t:return
    # Inverse mapping output pixels back to the texture.
    patch=im.transform((r-l,b-t),Image.Transform.AFFINE,
         (c/scale,s/scale,sx+(c*(l-tx)+s*(t-ty))/scale,
          -s/scale,c/scale,sy+(-s*(l-tx)+c*(t-ty))/scale),Image.Resampling.BILINEAR)
    canvas.alpha_composite(patch,(l,t))

def bone(canvas,im,a,b,origin,dest):
    sa=anchor(im,a);sb=anchor(im,b)
    sv=(sb[0]-sa[0],sb[1]-sa[1]);dv=(dest[0]-origin[0],dest[1]-origin[1])
    scale=max(.25,hypot(*dv)/max(.001,hypot(*sv)))
    angle=atan2(dv[1],dv[0])-atan2(sv[1],sv[0])
    put(canvas,im,sa,origin,angle,scale)

def projected_bone(canvas,im,a,b,origin,dest,width):
    """Foreshorten the skeletal axis independently of limb girth.

    An oblique gecko elbow changes visible *length* while stepping, not
    physical thickness. Map its original two sockets exactly to the live
    joint pair and keep a fixed cross-section; never scale the whole patch
    up to reach a farther toe. The original knit texture stays continuous.
    """
    sa=anchor(im,a);sb=anchor(im,b)
    sv=(sb[0]-sa[0],sb[1]-sa[1]);dv=(dest[0]-origin[0],dest[1]-origin[1])
    sl=hypot(*sv);dl=hypot(*dv)
    if sl<.001 or dl<.001:return
    us=(sv[0]/sl,sv[1]/sl);ud=(dv[0]/dl,dv[1]/dl)
    ns=(-us[1],us[0]);nd=(-ud[1],ud[0]);length=dl/sl
    ax=length*ud[0]*us[0]+width*nd[0]*ns[0]
    bx=length*ud[0]*us[1]+width*nd[0]*ns[1]
    ay=length*ud[1]*us[0]+width*nd[1]*ns[0]
    by=length*ud[1]*us[1]+width*nd[1]*ns[1]
    tx,ty=origin;sx,sy=sa
    corners=[(tx+ax*(x-sx)+bx*(y-sy),ty+ay*(x-sx)+by*(y-sy))
             for x,y in ((0,0),(im.width,0),(0,im.height),(im.width,im.height))]
    l=max(0,floor(min(q[0] for q in corners))-1);r=min(SIZE,ceil(max(q[0] for q in corners))+1)
    t=max(0,floor(min(q[1] for q in corners))-1);bot=min(SIZE,ceil(max(q[1] for q in corners))+1)
    if r<=l or bot<=t:return
    inv=1/(ax*by-ay*bx);ia=by*inv;ib=-bx*inv;ic=-ay*inv;id_=ax*inv
    patch=im.transform((r-l,bot-t),Image.Transform.AFFINE,
                       (ia,ib,sx+ia*(l-tx)+ib*(t-ty),
                        ic,id_,sy+ic*(l-tx)+id_*(t-ty)),Image.Resampling.BILINEAR)
    canvas.alpha_composite(patch,(l,t))

# Girth is a fixed species-independent projection of each species' own
# source anatomy, not a function of its moving target or gait speed.
def crawl_girth(kind,lower=False,far=False):
    girth=(.74 if lower else .77) if kind=='front' else (.86 if lower else .89)
    return girth*(.91 if far else 1.)


def knee(hip,foot,l1,l2,side):
    """Two-bone IK triangle. Returns a joint and reachable target."""
    hx,hy=hip;fx,fy=foot;dx=fx-hx;dy=fy-hy
    d=hypot(dx,dy)
    if d<.001:dx=0;dy=1;d=1.
    ux,uy=dx/d,dy/d
    r=clamp(d,abs(l1-l2)+.01,l1+l2-.01)
    a=(l1*l1-l2*l2+r*r)/(2*r)
    h=sqrt(max(0.,l1*l1-a*a))
    return (hx+ux*a+uy*h*side,hy+uy*a-ux*h*side),(hx+ux*r,hy+uy*r)

def foot_track(phase,motion,run,neutral_x,ground_y):
    """Continuous diagonal stance. The support paw travels back exactly
    with the body's stride; a smooth lift/swing/settle arc joins it."""
    duty=.72-.23*run
    cycle_distance=(24.+10.*run)*(384/224)
    stride=cycle_distance*duty*motion
    p=phase%1
    if p<duty:
        x=neutral_x+stride*(.5-p/duty);y=ground_y
    else:
        u=(p-duty)/(1-duty)
        # Hermite interpolation matches the outbound/inbound stance velocity.
        # Unlike linear flipback, the toe peels and settles without a jerk.
        tangent=-(1-duty)/duty
        travel=smooth(u)+tangent*(u*(1-u)*(1-2*u))
        x=neutral_x+stride*(-.5+travel)
        y=ground_y-(7.+5.*run)*motion*sin(pi*u)**1.7
    return (x,y)

def side_duty(run):
    # Three feet support a slow creep. As speed rises, the support time
    # decreases gradually into a diagonal gait.
    return .78-.17*run

def side_foot_track(phase,motion,run,neutral_x,ground_y):
    """Contact-point trajectory, not an ankle trajectory. Four sequential
    low lifts keep the body planted; a stance toe cancels body travel."""
    gain=smooth(motion/.30)
    duty=side_duty(run);cycle=(30.+8.*run)*(384/224)
    span=cycle*duty*gain
    p=phase%1
    if p<duty:return (neutral_x+span*(.5-p/duty),ground_y)
    u=(p-duty)/(1-duty);tangent=-(1-duty)/duty
    sweep=smooth(u)+tangent*(u*(1-u)*(1-2*u))
    return neutral_x+span*(-.5+sweep),ground_y-(4.8+3.*run)*gain*sin(pi*u)**2

def side_offsets(run):
    # Hind-left, front-left, hind-right, front-right: four evenly phased
    # support steps at crawl speed, becoming diagonal pairs at faster speeds.
    slow=(.50,.75,0.,.25);fast=(0.,.50,.50,0.)
    return tuple(a+((b-a+.5)%1-.5)*smooth(run) for a,b in zip(slow,fast))


@lru_cache(maxsize=32)
def lower_parts(skin,kind,far):
    im=part(skin,kind+'_lower',far);h=im.height;w=im.width
    cut=round(h*.64);alpha=im.getchannel('A')
    # Both textures overlap the same ankle socket by several pixels.
    # The foot's toe contact is calculated independently of the shin angle.
    shank=im.copy();mask=Image.new('L',im.size,255)
    mask.paste(0,(0,min(h,cut+2),w,h));shank.putalpha(ImageChops.multiply(alpha,mask))
    foot=im.copy();mask=Image.new('L',im.size,0)
    mask.paste(255,(0,max(0,cut-4),w,h));foot.putalpha(ImageChops.multiply(alpha,mask))
    return shank,foot

@lru_cache(maxsize=256)
def toe_offset(skin,kind,far,pitch):
    """Measured bottom of the actual visible foot outline, not a guessed
    ankle. A planted toe remains fixed even as the shin rotates around it."""
    _,foot=lower_parts(skin,kind,far);px,py=anchor(foot,(.53,.65))
    c,s=cos(pitch),sin(pitch);scale=.90
    alpha=foot.getchannel('A');p=alpha.load()
    points=[(scale*(c*(x-px)-s*(y-py)),scale*(s*(x-px)+c*(y-py)))
            for y in range(alpha.height) for x in range(alpha.width) if p[x,y]>100]
    floor_y=max(y for _,y in points)
    x=sum(x for x,y in points if y>floor_y-1.3)/max(1,sum(1 for _,y in points if y>floor_y-1.3))
    return x,floor_y

def side_joint(hip,ankle,front):
    # The visible segment lengths are projections of splayed limbs.
    reach=hypot(ankle[0]-hip[0],ankle[1]-hip[1])
    l1=max(15.,reach*.46+3.4)
    l2=max(17.,reach*.54+3.4)
    return knee(hip,ankle,l1,l2,-1 if front else 1)

def leg(canvas,skin,kind,hip,contact,far,phase,run,gain):
    front=kind=='front'
    upper=part(skin,kind+'_upper',far)
    shank,paw=lower_parts(skin,kind,far)
    from .crawler import blend_joint
    duty=side_duty(run);u=clamp((phase%1-duty)/(1-duty))
    # Small ankle roll during lift; a stance paw is flat on the ledge.
    pitch=round((.31*sin(2*pi*u)*gain if u>0 else 0.)*24)/24
    dx,dy=toe_offset(skin,kind,far,pitch)
    ankle_target=(contact[0]-dx,contact[1]-dy)
    # Side view of a splayed crawling limb: the segments foreshorten
    # as a knee/elbow swings outward in depth. Fixed long projected bones
    # forced an exaggerated, deep Z bend beneath the belly. Reproject to
    # the visible plane, preserving a relaxed bend and exact toe contact.
    joint,end=side_joint(hip,ankle_target,front)
    upper_layer=Image.new('RGBA',canvas.size);lower_layer=Image.new('RGBA',canvas.size)
    projected_bone(upper_layer,upper,(.28,.19),(.70,.80),hip,joint,crawl_girth(kind,far=far))
    projected_bone(lower_layer,shank,(.28,.17),(.53,.65),joint,end,crawl_girth(kind,lower=True,far=far))
    # Real ankle is shared by the shank and the independently posed paw.
    # Joint blend is internal only, preserving the foot's outer silhouette.
    paw_layer=Image.new('RGBA',canvas.size)
    put(paw_layer,paw,anchor(paw,(.53,.65)),end,pitch,scale=.90)
    limb=lower_layer
    blend_joint(limb,upper_layer,joint,8)
    blend_joint(limb,paw_layer,end,7)
    # Only the bottom of the foot is hidden by the ledge contact. The old
    # whole-body vertical correction made every landing lift the gecko.
    # Here the support plane is fixed; preserve all other body pixels.
    limit=min(192,ceil(contact[1]+2))
    if limit<SIZE:
        a=limb.getchannel('A');a.paste(0,(0,limit,SIZE,SIZE));limb.putalpha(a)
    canvas.alpha_composite(limb)

@lru_cache(maxsize=30)
def side_head(skin,blink):
    opened=part(skin,'head')
    if blink<.06:return opened
    closed=part(skin,'head_closed')
    if closed.size!=opened.size:return opened
    w,h=opened.size
    mask=Image.new('L',(w,h));d=ImageDraw.Draw(mask)
    # Isolated eye sockets; muzzle, skull and brows remain the same texture.
    d.ellipse((round(w*.43),round(h*.23),round(w*.84),round(h*.72)),fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(1.5))
    return Image.composite(Image.blend(opened,closed,clamp(blink)),opened,mask)


# Cropped head proportions are deliberately different from the cute upright
# idle sprites, matching the dorsal puppet's anatomical head-to-trunk ratio.
HEAD_SCALE={'leopard':.63,'crested':.60,'fat_tail':.64,'gargoyle':.62,'giant':.66}
BODY_WIDTH={'leopard':104,'crested':106,'fat_tail':104,'gargoyle':106,'giant':109}

def side_spine(skin,phase,motion,front=0.,rear=0.):
    """Live horizontal spine: hips and shoulder have their own rocking phase.
    The back stays low, with gentle alternating compression instead of hops."""
    gain=smooth(motion/.38);run=clamp(motion-1.)
    a=phase*2*pi
    width=BODY_WIDTH[skin]
    mid=180.5;cy=150.0
    stretch=1+.008*gain*sin(2*a+.7)
    hip=cy+gain*(.42*cos(a-.5)+.07*cos(2*a))+rear*.018
    shoulder=cy+gain*(.42*cos(a+pi-.1)+.06*cos(2*a+.55))+front*.018
    def center(x):
        t=clamp((x-(mid-width*.5))/(width))
        return hip+(shoulder-hip)*smooth(t)+gain*.37*sin(pi*t)*sin(a+.35)
    def slope(x):return atan2(center(x+1)-center(x-1),2.)
    return center,slope,mid,width*stretch

def horizontal_body(canvas,skin,center,mid,width):
    """Continuous inverse warp of the one torso texture along the spine."""
    tex=part(skin,'torso');w,h=tex.size
    l=floor(mid-width*.5)-2;r=ceil(mid+width*.5)+2
    t=floor(min(center(l),center(mid),center(r))-h*.5)-4
    b=ceil(max(center(l),center(mid),center(r))+h*.5)+4
    def source(x,y):return (w*.5+(x-mid)*w/width,h*.5+y-center(x))
    mesh=[]
    for x in range(l,r):
        mesh.append(((x-l,0,x-l+1,b-t),(*source(x,t),*source(x,b),*source(x+1,b),*source(x+1,t))))
    out=tex.transform((r-l,b-t),Image.Transform.MESH,mesh,Image.Resampling.BILINEAR)
    canvas.alpha_composite(out,(l,t))

def side_leg_config(center,mid,width):
    hind=mid-width*.30;shoulder=mid+width*.32
    # Set shoulder and hip sockets into the flanks; the forepaws reach
    # visibly ahead and hind paws trail behind. Splayed elbows and knees
    # catch the branch instead of four bunched feet beneath the belly.
    return (('hind',(hind,center(hind)-1),hind-20,186.,True),
            ('front',(shoulder,center(shoulder)-2),shoulder+21,186.,True),
            ('hind',(hind+2,center(hind+2)+2),hind-19,189.,False),
            ('front',(shoulder+2,center(shoulder+2)+1),shoulder+23,189.,False))

@lru_cache(maxsize=220)
def draw_puppet(skin,phase,motion,tail,blink,look,dock=False,tip=0.,front=0.,rear=0.,sleep=0.):
    """Side-on branch crawl. A natural-sized head, continuous low spine,
    separate hip/shoulder positions, rolling toes and a free tail tip."""
    gain=smooth(motion/.30);run=clamp(motion-1.)
    center,slope,mid,width=side_spine(skin,phase,motion,front,rear)
    if sleep:
        original=center
        def center(x):return original(x)+7*sleep
    img=Image.new('RGBA',(SIZE,SIZE))
    # The root moves with the rear hip, the tail flexes on its own layer.
    root=(mid-width*.38,center(mid-width*.38)+2)
    tc=part(skin,'tail')
    from .rig import bend_isolated_tail
    tailstage=Image.new('RGBA',(SIZE,SIZE))
    put(tailstage,tc,anchor(tc,(.88,.77)),root,slope(root[0])-.12-.035*run)
    if max(abs(tail),abs(tip))>.015:
        # The old fixed rectangle could cut the outer curled tip and
        # resample the joint when the body moved. Animate only the real
        # transparent tail extent and retain the planted root exactly.
        tailstage=bend_isolated_tail(tailstage,root,tail,-tip,(11.,22.,10.,30.),'walk')
    img.alpha_composite(tailstage)
    # Four support points, diagonal stepping pairs subtly staggered rather
    # than robotic lockstep. The planted paw keeps its own world contact.
    phase_offsets=side_offsets(run)
    config=side_leg_config(center,mid,width)
    feet=[]
    for offset,(kind,hip,x,y,far) in zip(phase_offsets,config):
        ft=side_foot_track(phase+offset,motion,run,x,y)
        if dock:ft=(x+(ft[0]-x)*.55,ft[1])
        feet.append((kind,hip,ft,far,phase+offset,run,gain))
    for args in feet[:2]:leg(img,skin,*args)
    horizontal_body(img,skin,center,mid,width)
    for args in feet[2:]:leg(img,skin,*args)
    head=side_head(skin,round(blink*5)/5)
    # The head rotates around a neck socket at the end of the torso, without
    # the upright kawaii head proportions. Move gently, eyes stay independent.
    neck_x=mid+width*.39
    neck=(neck_x,center(neck_x)-1)
    angle=.055+slope(neck_x)*.85 + gain*.020*sin(2*pi*phase+.7) + .027*look + front*.0015 + .12*sleep
    head_layer=Image.new('RGBA',(SIZE,SIZE))
    put(head_layer,head,anchor(head,(.17,.69)),neck,angle,scale=HEAD_SCALE[skin])
    from .crawler import blend_joint
    blend_joint(img,head_layer,neck,10)
    # The contact line is fixed by the IK toe targets, not by re-centering
    # the full sprite every frame. No body hop when one paw lands.
    return img
