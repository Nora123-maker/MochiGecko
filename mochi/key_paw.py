"""Physical keycap-to-paw constraints for the independent keyboard toy.

The same current two targets control actual geometry and visual keycap feedback.
No random taps, no history, no user-input strings. A contact point is a visible
toe on the selected physical keycap, with original articulated limb textures.
"""
from functools import lru_cache
from pathlib import Path
from math import hypot,atan2,cos,sin,sqrt,pi,floor,ceil
from PIL import Image,ImageDraw,ImageFilter,ImageChops,ImageOps
from .puppet import part,put,anchor,knee,lower_parts
from .crawler import blend_joint
from .rig import clamp,smooth
SIZE=384
_PAW_SCALE=.83
_LIMB_WIDTH={s:(.86,.83) for s in ('leopard','fat_tail','crested','gargoyle','giant')}
_ASSETS=Path(__file__).resolve().parent/'assets'

# Front-facing keyboard artwork's actual planted toe centers and shoulder
# sockets. These coordinates are source-stage points, not cap indices.
_REST={
 'leopard':((147.,168.),(207.,168.)),
 'fat_tail':((145.,169.),(210.,169.)),
 'crested':((153.,170.),(202.,170.)),
 'gargoyle':((153.,167.),(202.,167.)),
 'giant':((151.,167.),(207.,168.)),
}
_SHOULDERS={
 'leopard':((144.,139.),(211.,139.)),
 'fat_tail':((145.,140.),(211.,140.)),
 'crested':((150.,138.),(204.,138.)),
 'gargoyle':((150.,137.),(206.,137.)),
 'giant':((151.,137.),(212.,137.)),
}
# Individual silhouette mattes follow the old keyboard underneath the
# rear toes, the curved former wrists, and the soft lower belly. These
# are traced from each original keyboard sprite, not a common row crop.
# Exterior feet/tail retain their *original* antialiased perimeter.
_SEATED_EDGE={
 'leopard':((111,208),(115,190),(120,180),(125,171),(129,163),
            (131,157),(137,154),(145,153),(154,155),(160,159),(165,164),
            (173,166),(183,166),(191,164),(194,158),(200,154),(210,153),
            (219,155),(224,161),(229,168),(235,175),(241,184),(246,196),(246,208)),
 'fat_tail':((110,210),(114,190),(120,178),(126,169),(130,160),(134,156),
             (142,154),(151,154),(159,156),(165,164),(173,166),(184,166),
             (191,164),(195,157),(201,155),(211,154),(220,156),(226,161),
             (232,169),(237,179),(243,188),(248,210)),
 'crested':((124,210),(128,189),(133,177),(137,168),(139,161),(144,157),
            (152,156),(160,157),(168,162),(173,167),(181,169),(184,168),
            (187,164),(191,159),(200,157),(209,157),(217,160),(222,166),
            (230,175),(238,185),(245,210)),
 'gargoyle':((119,209),(123,190),(128,178),(132,169),(135,160),(139,155),
             (147,153),(156,154),(164,157),(171,160),(180,163),(184,163),
             (189,158),(194,154),(204,153),(213,154),(220,158),(225,165),
             (234,175),(242,186),(248,209)),
 'giant':((116,210),(120,189),(126,177),(131,168),(135,159),(139,155),
          (147,153),(157,154),(165,159),(171,162),(181,164),(187,163),
          (193,158),(200,154),(210,153),(219,155),(226,160),(231,168),
          (240,178),(247,190),(253,210)),
}

def rest_targets(skin):return tuple((x,174.) for x,y in _REST[skin])

def cap_center(code):
    from .key_feedback import keycap_boxes,KEY_LABELS
    b=keycap_boxes().get(code)
    if b:return ((b[0]+b[2])*.5,(b[1]+b[3])*.5)
    if code in KEY_LABELS:return (146.,203.75) # actual labelled AUX rail
    return None

def key_targets(codes,mouse_target=None,mouse_buttons=()):
    """One real selected cap per physical side. Prefer ordinary keys over
    modifiers on the *same* side only. Other held caps remain highlighted;
    two forepaws cannot physically press three separate keys at once."""
    from .key_feedback import _LEFT, _RIGHT, MODIFIERS, KEY_LABELS, keycap_boxes, MOUSE_ANCHOR
    codes=tuple(c for c in sorted(set(codes)) if c in KEY_LABELS)
    boxes=keycap_boxes()
    groups=[[],[]]
    for c in codes:
        if c not in boxes:side=0   # AUX rail lives on left
        else:side=1 if c in _LEFT else 0 # pet-left appears viewer-right
        groups[side].append(c)
    out=[]
    for side,group in enumerate(groups):
        if not group:out.append(None);continue
        ordinary=[c for c in group if c not in MODIFIERS]
        # Stable ordering independent of OS enumeration; no remembered codes.
        chosen=(ordinary or group)[0]
        out.append(cap_center(chosen))
    if mouse_buttons or mouse_target is not None:
        mx,my=mouse_target or MOUSE_ANCHOR
        if 'RMB' in mouse_buttons:delta=(4.05,12.5)
        elif 'MMB' in mouse_buttons:delta=(0.,11.75)
        elif 'LMB' in mouse_buttons:delta=(-4.05,12.5)
        else:delta=(0.,12.)
        # The mouse is viewer-right, unchanged. That paw takes the actual
        # mouse; a simultaneous viewer-left key still uses its own paw.
        # If both inputs need the same paw, both caps remain highlighted
        # without inventing a third paw or a long crossed arm.
        out[1]=(mx+delta[0],my+delta[1])
    return tuple(out)

def _dist(a,b):return hypot(a[0]-b[0],a[1]-b[1])

def _resolved(skin,codes,mouse_target,mouse_buttons,targets):
    rest=rest_targets(skin)
    found=key_targets(codes,mouse_target,mouse_buttons) if targets is None else targets
    return tuple(rest[i] if q is None else tuple(map(float,q)) for i,q in enumerate(found))

def _lean(skin,goals):
    """Whole animal glides towards distant physical targets while the board
    remains fixed. Mouse-only grasp parks the chest nearer the mouse; it does
    not unnaturally stretch one thin limb to the far side of the keyboard."""
    roots=_SHOULDERS[skin];rest=rest_targets(skin)
    active=[q[0]-roots[i][0] for i,q in enumerate(goals) if _dist(q,rest[i])>.65]
    if not active:return (0.,0.)
    # Keep the entire pet behind the desk even when reaching mouse or
    # bottom keys. Small sideward body shift, never forward into the board.
    shift=clamp(sum(active)/len(active)*.45,-22,22)
    return (shift,0.)

def _translate(image,x,y):
    if max(abs(x),abs(y))<.01:return image.copy()
    return image.transform(image.size,Image.Transform.AFFINE,(1,0,-x,0,1,-y),Image.Resampling.BILINEAR)

@lru_cache(maxsize=20)
def _limb_parts(skin,side):
    # Dedicated front-facing typing pieces: same thick, rounded shoulder,
    # lower forearm and plush toes on BOTH sides, no skinny side-walk art.
    d=_ASSETS/skin/'keyboard_rig'
    upper=Image.open(d/'upper.png').convert('RGBA')
    shank=Image.open(d/'lower.png').convert('RGBA')
    paw=Image.open(d/'paw.png').convert('RGBA')
    if side==0:
        upper=ImageOps.mirror(upper);shank=ImageOps.mirror(shank);paw=ImageOps.mirror(paw)
    return (upper,shank,paw,anchor(upper,(.5,.20)),anchor(upper,(.5,.81)),
            anchor(shank,(.5,.16)),anchor(shank,(.5,.80)),anchor(paw,(.5,.25)))

@lru_cache(maxsize=200)
def _toe(skin,side,angle_q):
    paw=_limb_parts(skin,side)[2];px,py=_limb_parts(skin,side)[-1]
    # Measure the actual opaque toe pad, then derive ankle from that foot.
    pitch=angle_q*pi/180;c,s=cos(pitch),sin(pitch);scale=_PAW_SCALE
    alpha=paw.getchannel('A');pix=alpha.load();pts=[]
    for y in range(alpha.height):
        for x in range(alpha.width):
            if pix[x,y]>100:
                dx,dy=x+.5-px,y+.5-py
                pts.append((scale*(c*dx-s*dy),scale*(s*dx+c*dy)))
    fy=max(y for _,y in pts)
    near=[x for x,y in pts if y>fy-1.1]
    return (sum(near)/len(near),fy)

def arm_joints(skin,side,target,lean=(0.,0.)):
    """Return exact root, elbow, ankle, toe-contact and paw pitch. The
    solver chooses joint lengths rather than clamping to the wrong key."""
    root=tuple(x+d for x,d in zip(_SHOULDERS[skin][side],lean));root=(root[0],root[1]+15.)
    dx=target[0]-root[0];dy=target[1]-root[1]
    # A gently rotating wrist, independent of the upper arm.
    angle=round(clamp(-dx*.12,-14,14))
    tx,ty=_toe(skin,side,angle)
    ankle=(target[0]-tx,target[1]-ty)
    reach=_dist(ankle,root)
    l1=max(2.,reach*.48+.65);l2=max(2.,reach*.52+.65)
    elbow,end=knee(root,ankle,l1,l2,-1 if side==0 else 1)
    contact=(end[0]+tx,end[1]+ty)
    return root,elbow,end,contact,angle

def _bone(canvas,im,sa,sb,origin,dest,width=.84):
    """Axial bone placement with a fixed limb thickness. Individual joint
    pieces keep their own texture width; only anatomical extension changes."""
    sx,sy=sa;ax,ay=sb[0]-sx,sb[1]-sy
    dx,dy=dest[0]-origin[0],dest[1]-origin[1]
    sl=max(1.,hypot(ax,ay));dl=max(.25,hypot(dx,dy))
    ux,uy=ax/sl,ay/sl;vx,vy=dx/dl,dy/dl
    along=dl/sl;across=width
    # source -> target matrix: rotate source bone to target, preserve width.
    m00=vx*along*ux+vy*across*uy
    m01=vx*along*uy-vy*across*ux
    m10=vy*along*ux-vx*across*uy
    m11=vy*along*uy+vx*across*ux
    ox,oy=origin
    corners=[(ox+m00*(x-sx)+m01*(y-sy),oy+m10*(x-sx)+m11*(y-sy))
             for x,y in ((0,0),(im.width,0),(0,im.height),(im.width,im.height))]
    l=max(0,floor(min(x for x,y in corners))-1);r=min(SIZE,ceil(max(x for x,y in corners))+1)
    t=max(0,floor(min(y for x,y in corners))-1);b=min(SIZE,ceil(max(y for x,y in corners))+1)
    if l>=r or t>=b:return
    det=m00*m11-m01*m10
    if abs(det)<1e-7:return
    i00,i01=m11/det,-m01/det;i10,i11=-m10/det,m00/det
    patch=im.transform((r-l,b-t),Image.Transform.AFFINE,
      (i00,i01,sx+i00*(l-ox)+i01*(t-oy),i10,i11,sy+i10*(l-ox)+i11*(t-oy)),Image.Resampling.BICUBIC)
    canvas.alpha_composite(patch,(l,t))

def _draw_arm(skin,side,target,lean):
    root,elbow,ankle,contact,angle=arm_joints(skin,side,target,lean)
    upper,shank,paw,ua,ub,la,lb,pa=_limb_parts(skin,side)
    a=Image.new('RGBA',(SIZE,SIZE));b=a.copy();c=a.copy()
    # Keep forelimb width plausible at extension. Independent paw width is
    # small enough to reveal the selected physical key's colored cap.
    uw,lw=_LIMB_WIDTH[skin]
    # Near keys use one unbroken plush wrist. The shoulder remains part
    # of the seated animal. As reach increases the upper segment emerges
    # progressively, preventing compressed accordion-like seams.
    k=smooth((_dist(root,ankle)-18.)/13.)
    joint=(root[0]+(elbow[0]-root[0])*k,root[1]+(elbow[1]-root[1])*k)
    _bone(b,shank,la,lb,joint,ankle,lw)
    if k>.02:
        _bone(a,upper,ua,ub,root,joint,uw)
        if k<1.:
            a.putalpha(a.getchannel('A').point(lambda q:round(q*smooth(k*1.6))))
        blend_joint(b,a,joint,7)
    put(c,paw,pa,ankle,angle*pi/180,_PAW_SCALE)
    blend_joint(b,c,ankle,7)
    return b

def _curve(points):
    # Catmull-Rom only smooths matte contours; no sprite deformation.
    out=[]
    for i in range(len(points)-1):
        p0=points[max(0,i-1)];p1=points[i];p2=points[i+1];p3=points[min(i+2,len(points)-1)]
        for k in range(5):
            t=k/5.;t2=t*t;t3=t2*t
            out.append(tuple(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t2+(-a+3*b-3*c+d)*t3)
                             for a,b,c,d in zip(p0,p1,p2,p3)))
    return out+[points[-1]]

@lru_cache(maxsize=10)
def _seated_matte(skin):
    ss=4;mask=Image.new('L',(SIZE*ss,SIZE*ss),255)
    contour=_curve(_SEATED_EDGE[skin])
    contour += [(contour[-1][0],SIZE),(contour[0][0],SIZE)]
    ImageDraw.Draw(mask).polygon([(round(x*ss),round(y*ss)) for x,y in contour],fill=0)
    # Soft fur edge on internal contact area; native external contour stays
    # byte-identical wherever matte is fully opaque.
    matte=mask.resize((SIZE,SIZE),Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(1.05))
    # All source keyboard props continue below the rear toes; fully remove
    # the old prop's faint antialiasing halo after their lowest edge.
    fade=Image.new('L',(SIZE,SIZE),255)
    d=ImageDraw.Draw(fade)
    for y in range(181,186):d.line((92,y,278,y),fill=round(255*(1.-smooth((y-180)/5.))))
    d.rectangle((92,186,278,SIZE-1),fill=0)
    return ImageChops.multiply(matte,fade)

def seated_body(image,skin):
    out=image.copy()
    out.putalpha(ImageChops.multiply(image.getchannel('A'),_seated_matte(skin)))
    return out

def _seat_arm(arm,body,root):
    """Blend just the shoulder socket into the same animal's coat. Fully
    opaque distal paw remains untouched, including exact cap contact."""
    alpha=arm.getchannel('A');original=body.getchannel('A')
    l=max(0,round(root[0]-16));t=max(0,round(root[1]-16))
    r=min(SIZE,round(root[0]+17));b=min(SIZE,round(root[1]+17))
    ap=alpha.crop((l,t,r,b));bp=original.crop((l,t,r,b));px=ap.load();under=bp.load()
    for y in range(b-t):
        for x in range(r-l):
            d=hypot(x+l-root[0],y+t-root[1])
            if d>=16:continue
            mix=(1.-smooth((d-5.)/11.))*.96*(under[x,y]/255.)
            px[x,y]=round(px[x,y]*(1-mix))
    alpha.paste(ap,(l,t));out=arm.copy();out.putalpha(alpha)
    return out

def split_key_paws(image,skin,codes=(),mouse_target=None,mouse_buttons=(),targets=None):
    """Return body (behind fixed board) and articulated arms (in front).

    Supply interpolated per-side coordinates for smooth target transitions.
    A neutral limb uses its authored toes; reaching limbs connect directly
    to the shoulder and follow the exact geometric key/button target.
    """
    goals=_resolved(skin,codes,mouse_target,mouse_buttons,targets);rest=rest_targets(skin)
    lean=_lean(skin,goals)
    # Keep only the seated animal and real rear feet. The entire body
    # stays behind the desk layer. Original little keyboard and toes
    # never reappear above the new board.
    base=seated_body(image,skin)
    body=_translate(base,*lean)
    arms=Image.new('RGBA',(SIZE,SIZE))
    for i,q in enumerate(goals):
        if _dist(q,rest[i])<=.65:
            # Park the neutral arm naturally on the near key rim relative
            # to the body, same exact plush texture as its active partner.
            dx,dy=lean
            planted=(rest[i][0]+dx,rest[i][1]+dy)
            arm=_draw_arm(skin,i,planted,lean)
        else:
            arm=_draw_arm(skin,i,q,lean)
        root=arm_joints(skin,i,planted if _dist(q,rest[i])<=.65 else q,lean)[0]
        arms.alpha_composite(_seat_arm(arm,body,root))
    return body,arms

def target_paws(image,skin,codes=(),mouse_target=None,mouse_buttons=(),t=0.,targets=None,board=None):
    """Compose a keyboard pet with fixed board and exact target paw contacts.
    'board' is optional full-stage RGBA layer including pressed keycaps."""
    body,arms=split_key_paws(image,skin,codes,mouse_target,mouse_buttons,targets)
    if board is not None:body.alpha_composite(board)
    body.alpha_composite(arms)
    return body
