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

def _mouse_arm_active(skin,side,target,mouse):
    return mouse and side==1 and target[0]>=rest_targets(skin)[side][0]+8

def _shoulder_motion(skin,side,target,lean):
    rest=rest_targets(skin)[side]
    dx=target[0]-(rest[0]+lean[0]);dy=target[1]-rest[1]
    return clamp(dx*.25,-7.5,7.5),clamp(dy*.20,-2.5,6.)

def arm_joints(skin,side,target,lean=(0.,0.),mouse=False):
    """Resolve a natural mouse grasp separately from keyboard presses."""
    if _mouse_arm_active(skin,side,target,mouse):
        sx,sy=_SHOULDERS[skin][1];root=(sx+lean[0]-1,sy+lean[1]-9)
        elbow=tuple(a+(b-a)*.45 for a,b in zip(root,target))
        wrist=tuple(a+(b-a)*.80 for a,b in zip(root,target))
        a,b,_=_MOUSE_NATIVE_ARM[skin]
        angle=(atan2(target[1]-root[1],target[0]-root[0])-atan2(b[1]-a[1],b[0]-a[0]))*180/pi
        return root,elbow,wrist,target,angle
    sx,sy=_SHOULDERS[skin][side];mx,my=_shoulder_motion(skin,side,target,lean)
    root=(sx+lean[0]+mx,sy+lean[1]+5+my)
    dx,dy=target[0]-root[0],target[1]-root[1];px,py=_toe(skin,side,0)
    angle=clamp(atan2(-dx,max(8,dy))*180/pi+atan2(px,py)*180/pi,-40,40)
    rad=angle*pi/180;c,s=cos(rad),sin(rad);tx,ty=c*px-s*py,s*px+c*py
    ankle=(target[0]-tx,target[1]-ty)
    ax,ay=ankle[0]-root[0],ankle[1]-root[1];rr=max(1,hypot(ax,ay));bend=min(3.2,rr*.10)*(1 if side==1 else -1)
    elbow=(root[0]+ax*.46+ay/rr*bend,root[1]+ay*.46-ax/rr*bend)
    return root,elbow,ankle,target,angle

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

# Complete forelimb sampled from original idle artwork: shoulder, elbow,
# palm and all toes in one texture. No separately recolored stripes.
_MOUSE_NATIVE_ARM={
 'leopard':((204,132),(199,187),[(201,132),(209,132),(218,139),(224,149),(223,159),(216,170),(213,175),(219,181),(220,189),(211,192),(184,192),(181,184),(183,178),(191,173),(194,163),(195,151),(197,140)]),
 'crested':((205,129),(202,188),[(199,127),(208,129),(216,137),(217,146),(214,156),(211,170),(225,176),(229,185),(227,191),(183,193),(178,184),(183,177),(193,170),(195,160),(197,151),(195,140)]),
 'fat_tail':((209,134),(201,189),[(204,132),(212,133),(220,139),(223,148),(222,160),(218,171),(221,178),(223,190),(216,193),(183,193),(180,186),(184,178),(195,173),(196,164),(199,152),(200,141)]),
 'gargoyle':((207,125),(201,184),[(200,121),(209,123),(215,131),(219,142),(219,155),(215,167),(212,173),(225,177),(227,187),(215,192),(182,192),(179,181),(186,174),(194,171),(194,160),(194,149),(197,136)]),
 'giant':((213,123),(207,188),[(207,120),(217,123),(223,130),(228,142),(227,154),(223,165),(223,173),(231,178),(232,189),(224,192),(187,192),(185,184),(198,176),(199,168),(201,155),(204,141),(204,130)])
}
@lru_cache(maxsize=5)
def _mouse_arm_texture(skin):
    from .sprites import sprite
    from .proportions import compact_head
    im=compact_head(sprite(skin,'idle',0),skin,'idle')
    a,b,poly=_MOUSE_NATIVE_ARM[skin]
    mask=Image.new('L',(SIZE*3,SIZE*3));ImageDraw.Draw(mask).polygon([(x*3,y*3) for x,y in poly],fill=255)
    mask=mask.resize((SIZE,SIZE),Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(.55))
    im=im.copy();im.putalpha(ImageChops.multiply(im.getchannel('A'),mask))
    box=(176,115,239,195)
    crop=im.crop(box);ax,ay=a[0]-176,a[1]-115;bx,by=b[0]-176,b[1]-115
    # Keep the same shoulder width but foreshorten the full original palm
    # into the same seated perspective as the opposite keyboard paw.
    # Scale only across the limb's original axis; toes remain connected.
    mesh=[]
    def source_point(x,y):
        f=clamp((y-ay)/max(1,by-ay),0.,1.)
        center=ax+(bx-ax)*f
        w=1.-.29*smooth((f-.58)/.37)
        return (center+(x-center)/w,y)
    for y in range(crop.height):
        y1=y+1
        mesh.append(((0,y,crop.width,y1),
                     (*source_point(0,y),*source_point(0,y1),
                      *source_point(crop.width,y1),*source_point(crop.width,y))))
    crop=crop.transform(crop.size,Image.Transform.MESH,mesh,Image.Resampling.BICUBIC)
    return crop,(ax,ay),(bx,by)

def _draw_mouse_arm(skin,target,lean):
    root,_,_,_,_=arm_joints(skin,1,target,lean,True)
    im,sa,sb=_mouse_arm_texture(skin);out=Image.new('RGBA',(SIZE,SIZE))
    _bone(out,im,sa,sb,root,target,.80)
    return out

def _draw_arm(skin,side,target,lean,mouse=False):
    if _mouse_arm_active(skin,side,target,mouse):return _draw_mouse_arm(skin,target,lean)
    root,e,w,q,a=arm_joints(skin,side,target,lean)
    upper,shank,paw,ua,ub,la,lb,pa=_limb_parts(skin,side)
    out=Image.new('RGBA',(SIZE,SIZE));lower=out.copy();p=out.copy()
    _bone(out,upper,ua,ub,root,e,.91);_bone(lower,shank,la,lb,e,w,.89)
    blend_joint(out,lower,e,8);put(p,paw,pa,w,a*pi/180,_PAW_SCALE);blend_joint(out,p,w,8)
    return out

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

def _move_seated_shoulder(body,skin,i,q,lean):
    from .rig import flexible_patch
    mx,my=_shoulder_motion(skin,i,q,lean)
    if abs(mx)+abs(my)<.05:return body
    sx,sy=_SHOULDERS[skin][i];x=sx+lean[0];y=sy+lean[1]
    poly=((x-12,y-9),(x+11,y-9),(x+14,y+10),(x+11,y+18),(x-12,y+18),(x-15,y+7))
    warped=flexible_patch(body,poly,(x,y-10),-mx*1.8,dx=mx*.65,dy=my*.65)
    mask=Image.new('L',(SIZE,SIZE));d=ImageDraw.Draw(mask)
    d.rounded_rectangle((round(x-15),round(y-6),round(x+15),round(y+20)),radius=6,fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(2.2));mask.paste(0,(0,0,SIZE,129))
    return Image.composite(warped,body,mask)

def _mouse_torso_underfill(image,body,skin,lean):
    im=seated_body(image,skin)
    x=round(_SHOULDERS[skin][1][0]-25)
    mask=Image.new('L',(SIZE,SIZE));d=ImageDraw.Draw(mask)
    d.ellipse((x-9,142,x+12,166),fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(1.0));im.putalpha(ImageChops.multiply(im.getchannel('A'),mask))
    under=_translate(im,11+lean[0],lean[1]);under.alpha_composite(body)
    return under

def _mix_rgba(a,b,m):
    # Premultiply before blending. Retain all identical original pixels
    # exactly, including the head and tail beyond the local arm transition.
    if m<=0:return a
    if m>=1:return b
    diff=ImageChops.difference(a,b)
    changed=diff.getchannel(0)
    for c in diff.split()[1:]:changed=ImageChops.lighter(changed,c)
    changed=changed.point(lambda x:255 if x else 0)
    mixed=Image.blend(a.convert('RGBa'),b.convert('RGBa'),m).convert('RGBA')
    return Image.composite(mixed,a,changed)

def _transition_mouse_arm(skin,q,lean,m):
    if m<=0:return _draw_arm(skin,1,q,lean,False),arm_joints(skin,1,q,lean,False)[0]
    if m>=1:return _draw_mouse_arm(skin,q,lean),arm_joints(skin,1,q,lean,True)[0]
    kr=arm_joints(skin,1,q,lean,False)[0];x,y=_SHOULDERS[skin][1]
    mr=(x+lean[0]-1,y+lean[1]-9)
    root=tuple(a+(b-a)*m for a,b in zip(kr,mr))
    dx,dy=q[0]-root[0],q[1]-root[1];px,py=_toe(skin,1,0)
    ang=clamp(atan2(-dx,max(8,dy))*180/pi+atan2(px,py)*180/pi,-40,40)
    rad=ang*pi/180;c,s=cos(rad),sin(rad)
    w=(q[0]-c*px+s*py,q[1]-s*px-c*py)
    ax,ay=w[0]-root[0],w[1]-root[1];rr=max(1.,hypot(ax,ay));bend=min(3.2,rr*.10)*(1-m)
    e=(root[0]+ax*.46+ay/rr*bend,root[1]+ay*.46-ax/rr*bend)
    u,l,p,ua,ub,la,lb,pa=_limb_parts(skin,1)
    normal=Image.new('RGBA',(SIZE,SIZE));lo=normal.copy();palm=normal.copy()
    _bone(normal,u,ua,ub,root,e,.91);_bone(lo,l,la,lb,e,w,.89);blend_joint(normal,lo,e,8)
    put(palm,p,pa,w,rad,_PAW_SCALE);blend_joint(normal,palm,w,8)
    native=Image.new('RGBA',(SIZE,SIZE));im,sa,sb=_mouse_arm_texture(skin);_bone(native,im,sa,sb,root,q,.80)
    return _mix_rgba(normal,native,m),root

def split_key_paws(image,skin,codes=(),mouse_target=None,mouse_buttons=(),targets=None,mouse_mix=None):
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
    if mouse_mix is not None:
        m=clamp(mouse_mix,0,1)*smooth((goals[1][0]-rest[1][0]-2.)/20.)
        for i,q in enumerate(goals):
            if _dist(q,rest[i])<=.65:q=(rest[i][0]+lean[0],rest[i][1]+lean[1])
            if i==0 or m==0:
                body=_move_seated_shoulder(body,skin,i,q,lean)
                arm=_draw_arm(skin,i,q,lean,False);root=arm_joints(skin,i,q,lean,False)[0]
            else:
                if m<1:body=_mix_rgba(body,_move_seated_shoulder(body,skin,1,q,lean),1-m)
                arm,root=_transition_mouse_arm(skin,q,lean,m)
            arms.alpha_composite(_seat_arm(arm,body,root))
        if m>0:
            under=_mouse_torso_underfill(image,body,skin,lean)
            body=under if m==1 else _mix_rgba(body,under,m)
        return body,arms
    for i,q in enumerate(goals):
        mouse_arm=i==1 and (mouse_target is not None or bool(mouse_buttons))
        if _dist(q,rest[i])<=.65:q=(rest[i][0]+lean[0],rest[i][1]+lean[1])
        if not _mouse_arm_active(skin,i,q,mouse_arm):body=_move_seated_shoulder(body,skin,i,q,lean)
        arm=_draw_arm(skin,i,q,lean,mouse_arm)
        root=arm_joints(skin,i,q,lean,mouse_arm)[0]
        arms.alpha_composite(_seat_arm(arm,body,root))
    if _mouse_arm_active(skin,1,goals[1],mouse_target is not None or bool(mouse_buttons)):body=_mouse_torso_underfill(image,body,skin,lean)
    return body,arms

def target_paws(image,skin,codes=(),mouse_target=None,mouse_buttons=(),t=0.,targets=None,board=None,mouse_mix=None):
    """Compose a keyboard pet with fixed board and exact target paw contacts.
    'board' is optional full-stage RGBA layer including pressed keycaps."""
    body,arms=split_key_paws(image,skin,codes,mouse_target,mouse_buttons,targets,mouse_mix)
    if board is not None:body.alpha_composite(board)
    body.alpha_composite(arms)
    return body
