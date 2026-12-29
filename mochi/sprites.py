"""Original alpha assets; rendering transformations retain full sprite geometry."""
from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageOps, ImageDraw, ImageChops
from math import sin,cos,pi
from .puppet import draw_puppet
from .crawler import draw_crawler
from .engine import Point,outward
from .actions import act,angry_act
from .proportions import compact_head,compact_head_right
from .expression import angry_life
from .rig import blink_amount,eye_patch,arms,deform,smooth,tail_layer,head_layer,eyeballs,paw_layer,wave_paw,isolated_tail,bend_isolated_tail,TAIL_MOTION

ASSETS=Path(__file__).parent/'assets'
from .skins import SKINS,family
CANVAS=384
IDLE_ACTIONS=frozenset(("idle_tail","idle_scan","idle_stretch","idle_eye"))

@lru_cache(maxsize=64)
def files(skin,state):
    if skin not in SKINS or state not in ('idle','walk','typing','keyboard','affection','feed','lick','hunt','run','social','angry'):
        raise ValueError('Unknown skin or state')
    p=tuple(sorted((ASSETS/skin/state).glob('*.png')))
    if not p: raise ValueError(f'No images: {skin}/{state}')
    return p

def index_for(skin,state,elapsed,tap=0,phase=0):
    n=len(files(skin,state))
    if state=='keyboard':
        # The keyboard remains on the desk for a short time; after the tap
        # both paws settle on it. A blink is independent of typing frequency.
        blink=4.35<elapsed%4.8<4.66
        if blink:return 5 if family(skin)=='leopard' else 2
        if phase<.075:return 1 if tap%2==0 else 3
        if phase<.18:return 2 if family(skin)=='leopard' and tap%2==0 else 4
        return 0
    if state in ('affection','feed'):
        return min(n-1,max(0,int(phase*n)))
    if state=='typing':return 1 if tap%2==0 else 3
    if state=='idle':
        phase=elapsed%5.2
        return 0 if phase<4.2 else min(n-1,int((phase-4.2)*n))
    return int(elapsed*10)%n

@lru_cache(maxsize=128)
def sprite(skin,state,index,angle=0,flip=False):
    paths=files(skin,state)
    im=Image.open(paths[index%len(paths)]).convert('RGBA')
    if flip:im=ImageOps.mirror(im)
    baseline={'keyboard':180,'affection':192,'feed':190,'lick':192,'hunt':192,'run':192,'social':192}.get(state)
    if baseline is None:baseline=SKINS[skin][{'idle':1,'angry':1,'walk':2,'typing':3}[state]]
    canvas=Image.new('RGBA',(CANVAS,CANVAS))
    canvas.alpha_composite(im,(CANVAS//2-im.width//2,CANVAS//2-baseline))
    if angle:canvas=canvas.rotate(angle,Image.Resampling.BICUBIC,expand=False)
    return canvas

def blend_rgba(a,b,t):
    """Premultiplied-alpha easing; transparent texture edges never turn dark.
    Exact source frames are returned at endpoints, without extra resampling."""
    if t<=0:return a
    if t>=1:return b
    return Image.blend(a.convert('RGBa'),b.convert('RGBa'),smooth(t)).convert('RGBA')

def timeline_mix(skin,state,phase):
    """Short eased in-between at authored mouth or expression keyframes,
    retaining long readable pose holds. Never tween the rest/face rig."""
    p=max(0.,min(1.,phase))
    if state in ('feed','affection','hunt'):
        # Interpolate continuously over the entire pose trajectory. Keyframe
        # positions are chronological, not static images held then dissolved.
        if state=='feed':
            n=len(files(skin,'feed'));frames=tuple(range(n))
            times=tuple(i/(n-1) for i in range(n))
        elif state=='affection':
            frames=(0,2,1,2,3);times=(0.,.12,.40,.74,1.)
        else:
            frames=(0,1,2,3);times=(0.,.31,.64,1.)
        for j,(lo,hi) in enumerate(zip(times,times[1:])):
            if p<=hi:return frames[j],frames[j+1],max(0.,min(1.,(p-lo)/max(.001,hi-lo)))
        return frames[-1],frames[-1],0.
    elif state=='angry':
        frames=(0,1);bounds=(.65,);width=.10
    elif state=='wave':
        frames=(0,1,0);bounds=(.15,.84);width=.055
    else:raise ValueError(state)
    for j,b in enumerate(bounds):
        lo=max(0.,b-width);hi=min(1.,b+width)
        if p<lo:return frames[j],frames[j],0.
        if p<=hi:return frames[j],frames[j+1],(p-lo)/max(.001,hi-lo)
    return frames[-1],frames[-1],0.

@lru_cache(maxsize=96)
def mixed_action(skin,state,phase):
    if skin=='giant' and state=='wave':
        from .idle_social import giant_social
        return giant_social(state,phase)
    if state in ('feed','affection','hunt'):return act(skin,state,phase,compact=True)
    a,b,t=timeline_mix(skin,state,phase)
    asset={'affection':'lick','wave':'social'}.get(state,state)
    def frame(index):
        im=sprite(skin,asset,index)
        if state=='wave':
            if index==1:im=wave_paw(im,skin,phase)
            return compact_head(im,skin,'social',index)
        return im
    first=frame(a)
    if a==b:return first
    return blend_rgba(first,frame(b),t)

def visual_family(pose):
    """Treat movement/rest on the same rig as one visual family."""
    if pose.ledge and pose.state in ('walk','idle','groom'):return 'side'
    if pose.profile or pose.state in ('walk','run','align','dock','climb','groom'):return 'dorsal'
    if pose.state in IDLE_ACTIONS or pose.state in ('angry','feed','hunt','affection','idle','track','stroke'):return 'front'
    return pose.state


def animation_key(skin,pose,elapsed):
    """Quantized animation channels, shared by the native renderer and preview."""
    state=pose.state
    if state=='groom':
        from dataclasses import replace
        g=sin(pose.phase*4*pi)*smooth(pose.phase/.1)*smooth((1-pose.phase)/.14)
        pose=replace(pose,tail=.62*g,tail_tip=.68*sin(pose.phase*4*pi-.65)*smooth(pose.phase/.1)*smooth((1-pose.phase)/.14),look_x=.7*sin(pose.phase*2*pi))
    if state in IDLE_ACTIONS:return ('idle_action',state,round(pose.phase*120)/120)
    if state=='angry':return ('angry',round(pose.phase*300)/300)
    if state=='tree_sleep':
        return ('tree_sleep',round(smooth(pose.phase)*12)/12,round(sin(elapsed*.85)*8)/8)
    if pose.ledge and state in ('walk','idle','groom'):
        return ('ledge',round((pose.side_gait if getattr(pose,'side_gait',None) is not None else pose.gait)*90)/90,round(pose.locomotion*24)/24,
                round(pose.tail*16)/16,round(blink_amount(elapsed)*5)/5,
                round(pose.look_x*10)/10,round(pose.tail_tip*16)/16,round(pose.front_bend),round(pose.rear_bend))
    if pose.profile or state in ('walk','run','align','dock','climb'):
        # Dorsal climbing puppet: head-first travel, separate flexible spine
        # and diagonal feet. Pose heading is independent of edge normal.
        heading=pose.heading if pose.heading is not None else -pose.angle+(180 if pose.flip else 0)
        return ('crawler',round(pose.gait*72)/72,round(pose.locomotion*24)/24,
                round(pose.tail*16)/16,round(blink_amount(elapsed)*5)/5,
                round(pose.front_bend),round(pose.rear_bend),round(pose.look_x*10)/10,round(pose.tail_tip*16)/16,round(heading)%360)
    if state in ('walk','run'):
        idx=int(pose.gait*len(files(skin,state)))%len(files(skin,state))
    elif state in ('idle','keyboard','peek','track','stroke','sniff'):idx=0
    elif state=='wave':idx=1 if .15<pose.phase<.84 else 0
    elif state=='settle':idx=2
    elif state=='sleep':idx=3
    elif state=='affection':
        p=pose.phase
        idx=0 if p<.04 else 2 if p<.31 else 1 if p<.66 else 2 if p<.84 else 3
    elif state=='hunt':
        p=pose.phase
        idx=0 if p<.29 else 1 if p<.49 else 2 if p<.83 else 3
    else:idx=index_for(skin,state,elapsed,pose.tap,pose.phase)
    tail=round(pose.tail*14)/14
    blink=round(blink_amount(elapsed)*5)/5
    lx=round(pose.look_x*12)/12;ly=round(pose.look_y*12)/12
    reach=round(pose.reach*8)/8
    gait=round(pose.gait*12)/12 if state in ('track','stroke') else 0.
    stride=round(pose.stride*6)/6 if state in ('track','stroke') else 0.
    phase=round(pose.phase*(180 if state=='feed' else 90 if state in ('affection','hunt') else 60))/(180 if state=='feed' else 90 if state in ('affection','hunt') else 60) if state in ('keyboard','peek','wave','affection','hunt','feed') or (skin=='giant' and state=='sniff') else 0
    breath=round(sin(elapsed*2.0)*3)/3
    if state=='keyboard':phase=min(.25,phase)
    if state in ('feed','settle','sleep'):tail=blink=lx=ly=breath=reach=0
    return (idx,tail,blink,lx,ly,phase,breath,reach,gait,stride,round(pose.tail_tip*16)/16)

@lru_cache(maxsize=96)
def tailed_base(skin,state,index,tail,tip=0.):
    return tail_layer(sprite(skin,state,index),skin,state,tail,tip)

@lru_cache(maxsize=1)
def _tail_output_mask():
    # A gradual transition is outside the protected front sprite area.
    row=bytes(round(255*smooth((x-219)/10)) for x in range(CANVAS))
    return Image.frombytes('L',(CANVAS,1),row).resize((CANVAS,CANVAS))

@lru_cache(maxsize=16)
def front_layers(skin,state='idle',idx=0):
    """Prepare immutable authored tail, body and their neutral proportions.
    Never split a posed head: the head's moving contour could contain tail.
    """
    original=sprite(skin,state,idx)
    pivot,cut,_,part=isolated_tail(original,skin,state)
    body=original.copy()
    body.putalpha(ImageChops.multiply(original.getchannel('A'),ImageChops.invert(cut)))
    return pivot,body,compact_head(body,skin,state),compact_head(part,skin,state)

def front_compose(body,part,pivot=None):
    """Occlusion is the actual foreground alpha, not an arbitrary x region."""
    result=part.copy()
    result.alpha_composite(body)
    ba=body.getchannel('A');ta=part.getchannel('A')
    result.paste(body,mask=ba.point(lambda a:255 if a>=200 else 0))
    if pivot is not None:
        from .rig import root_mask
        # Complementary antialiased body/tail samples at the buried socket
        # should add back to the original silhouette, not multiply down
        # into a dark translucent stitch when composited.
        mask=ImageChops.multiply(root_mask(pivot,25,27),
                ImageChops.multiply(ba.point(lambda a:255 if 0<a<200 else 0),
                                    ta.point(lambda a:255 if a else 0)))
        result.putalpha(Image.composite(ImageChops.add(ba,ta),result.getchannel('A'),mask))
    return result

@lru_cache(maxsize=96)
def rigged(skin,state,idx,tail,blink,lx,ly,phase,breath,reach,gait,stride,tip,tap):
    if state=='wave':return mixed_action(skin,state,phase)
    if skin=='giant' and state in ('sniff','settle','sleep'):
        from .idle_social import giant_social
        return giant_social(state,phase,lx,ly)
    if state in ('sniff','settle','sleep'):return compact_head(sprite(skin,'social',idx),skin,'social',idx)
    if state=='run':
        # A separate original four-frame gallop, not a sped-up walk.
        return sprite(skin,'run',idx)
    if state in ('affection','hunt','feed'):return mixed_action(skin,state,phase)
    if state not in ('idle','keyboard','walk','peek','track','stroke'):
        return sprite(skin,state,idx)
    if state=='walk':
        return tailed_base(skin,'walk',idx,tail)
    base_state='keyboard' if state=='keyboard' else 'idle'
    pivot,raw_body,neutral_body,neutral_tail=front_layers(skin,base_state)
    im=raw_body
    if state=='keyboard':
        amount=smooth(phase/.055) if phase<.055 else smooth((.22-phase)/.165)
        if tap==2:
            # Both physical sides are pressed. Reuse authored, disjoint paw
            # patches; this never crossfades the face/coat or key labels.
            im=arms(im,front_layers(skin,'keyboard',1)[1],skin,0,amount)
            im=arms(im,front_layers(skin,'keyboard',3)[1],skin,1,amount)
        else:im=arms(im,front_layers(skin,'keyboard',1 if tap%2==0 else 3)[1],skin,tap,amount)
    if state in ('track','stroke'):
        if stride>.18:
            foot=cos(2*pi*gait)
            im=paw_layer(im,skin,-1 if foot<0 else 1,ly,max(.17*reach,abs(foot)*stride))
        else:im=paw_layer(im,skin,lx,ly,reach)
    # Eye sprite and head are independent. A wink during peek reacts to nearby
    # mouse activity; it never moves the whole face or changes the silhouette.
    if state=='stroke':blink=max(blink,.68*reach)
    if blink:
        closed=sprite(skin,base_state,3 if base_state=='idle' else 5)
        im=eye_patch(im,closed,skin,base_state,blink)
    elif state=='peek' and reach>.15 and .38<phase<.56:
        im=eye_patch(im,sprite(skin,'idle',3),skin,'idle',.95,eye=0 if lx<0 else 1)
    else:im=eyeballs(im,skin,base_state,lx,ly)
    im=head_layer(im,skin,base_state,lx,ly)
    # Move only the immutable independent tail AFTER the head/body pose.
    # All gaze, paw, eyelid and compact transforms run on a tail-free body.
    if im is raw_body and max(abs(tail),abs(tip))<.015:
        return compact_head(sprite(skin,base_state,0),skin,base_state)
    body=neutral_body if im is raw_body else compact_head(im,skin,base_state)
    part=neutral_tail
    if max(abs(tail),abs(tip))>=.015:
        part=bend_isolated_tail(part,pivot,tail,tip,TAIL_MOTION[skin],base_state)
    return front_compose(body,part,pivot=pivot)

def window_occlusion(im,pose,window,panel_size=224):
    """Simulate being behind the real foreground window with a transparent
    cutout. The native overlay never paints pixels on the covered content."""
    if window is None:return im
    from math import floor,ceil
    scale=CANVAS/panel_size
    l=max(0,floor((window.x-pose.point.x)*scale+CANVAS/2))
    r=min(CANVAS,ceil((window.right-pose.point.x)*scale+CANVAS/2))
    t=max(0,floor((window.y-pose.point.y)*scale+CANVAS/2))
    b=min(CANVAS,ceil((window.bottom-pose.point.y)*scale+CANVAS/2))
    if r<=l or b<=t:return im
    out=im.copy();a=out.getchannel('A')
    a.paste(0,(l,t,r,b))
    if pose.state=='peek':
        # The hidden window masks the torso; the high curling tail can
        # still leave a separate little island above the sill. Keep the
        # connected face, not the disjoint tail tip. Preserve edge alpha.
        columns=a.point(lambda v:255 if v>16 else 0).getprojection()[0]
        spans=[];start=None
        for x,on in enumerate([*columns,0]):
            if on and start is None:start=x
            elif not on and start is not None:
                spans.append((start,x));start=None
        if len(spans)>1:
            left,right=max(spans,key=lambda p:p[1]-p[0])
            if left>2:a.paste(0,(0,0,left-2,CANVAS))
            if right<CANVAS-2:a.paste(0,(right+2,0,CANVAS,CANVAS))
    out.putalpha(a);return out

def alpha_hits_window(im,point,window,panel_size=224):
    if window is None:return False
    from math import floor,ceil
    scale=CANVAS/panel_size
    l=max(0,floor((window.x-point.x)*scale+CANVAS/2))
    r=min(CANVAS,ceil((window.right-point.x)*scale+CANVAS/2))
    t=max(0,floor((window.y-point.y)*scale+CANVAS/2))
    b=min(CANVAS,ceil((window.bottom-point.y)*scale+CANVAS/2))
    if r<=l or b<=t:return False
    return im.getchannel('A').crop((l,t,r,b)).point(lambda a:255 if a>16 else 0).getbbox() is not None

def fit_outside_window(im,pose,window,screen,panel_size=224,edge=False):
    """Never clip an ordinary pet in half. If its precise alpha silhouette
    overlaps the real window, move the whole intact character just outside.
    The only intended mask is explicit peekaboo, handled separately."""
    p=pose.point
    if window is None or not alpha_hits_window(im,p,window,panel_size):return p
    box=im.getchannel('A').point(lambda a:255 if a>16 else 0).getbbox()
    if box is None:return p
    scale=panel_size/CANVAS
    left,top,right,bottom=(p.x+(box[0]-192)*scale,p.y+(box[1]-192)*scale,p.x+(box[2]-192)*scale,p.y+(box[3]-192)*scale)
    normal=outward(pose.angle) if edge else None
    candidates=[]
    # First try the outward normal; the body remains on its intended ledge.
    if normal is not None:
        for d in range(1,105,2):
            q=Point(p.x+normal.x*d,p.y+normal.y*d)
            if not alpha_hits_window(im,q,window,panel_size):
                candidates.append(q);break
    # Conservative, exact whole-alpha-bounds separation on each real side.
    shifts=[(window.x-right-.8,0),(window.right-left+.8,0),
            (0,window.y-bottom-.8),(0,window.bottom-top+.8)]
    candidates.extend(Point(p.x+dx,p.y+dy) for dx,dy in shifts)
    def fits(q):
        dx=q.x-p.x;dy=q.y-p.y
        return (screen.x<=left+dx and right+dx<=screen.right and
                screen.y<=top+dy and bottom+dy<=screen.bottom and
                not alpha_hits_window(im,q,window,panel_size))
    candidates=[q for q in candidates if fits(q)]
    if not candidates:return None
    if normal is not None:
        preferred=[q for q in candidates if (q.x-p.x)*normal.x+(q.y-p.y)*normal.y>0]
        if preferred:candidates=preferred
    return min(candidates,key=lambda q:q.distance(p))

@lru_cache(maxsize=72)
def idle_action(skin,state,phase):
    # Each module poses only original artwork's local joints, eyes and
    # tongue, and returns the corrected neutral texture at both endpoints.
    if state=='idle_tail':
        from .tail_groom import tail_groom
        return tail_groom(skin,phase)
    from .idle_social import idle_social
    return idle_social(skin,state,phase)

def compose_pose(skin,pose,elapsed,include_habitat=True,*,keyboard_codes=(),mouse_buttons=(),keyboard_demo=False,include_keyboard=True,mouse_target=None,paw_targets=None,mouse_mix=None):
    # Animate small body parts, not the entire picture. Portal scale is retained
    # deliberately as a separate teleport visual effect.
    state=pose.state
    angle=int(round(pose.angle))%360
    key=animation_key(skin,pose,elapsed)
    if key[0]=='idle_action':
        im=idle_action(skin,key[1],key[2])
        if pose.flip:im=ImageOps.mirror(im)
    elif key[0]=='angry':
        p=key[1]
        im=compact_head(angry_act(skin,p),skin)
        if pose.flip:im=ImageOps.mirror(im)
    elif key[0]=='tree_sleep':
        rest,breath=key[1:]
        im=draw_puppet(skin,0.,0.,.08*breath,rest,0.,tip=.05*breath,sleep=rest)
        angle=0
    elif key[0]=='ledge':
        phase,motion,tail,blink,look,tip,front,rear=key[1:]
        im=draw_puppet(skin,phase,motion,tail,blink,look,tip=tip,front=front,rear=rear)
        if pose.flip:im=ImageOps.mirror(im)
        # Feet sit just over the edge like a branch. Baseline is 192;
        # window path is 38 points away. 69 texture pixels = 40.25 pt.
        shifted=Image.new('RGBA',(CANVAS,CANVAS))
        shifted.alpha_composite(im,(0,69));im=shifted
    elif key[0]=='crawler':
        im=draw_crawler(skin,*key[1:-1]);angle=(-90-key[-1])%360
    else:
        # The keyboard arm joints follow physical coordinates, never a timer-driven tap index.
        if state=='keyboard':
            key=list(key);key[5]=.25
        im=rigged(skin,state,*key,pose.tap)
        if state=='keyboard':
            from .key_feedback import keyboard_board,keyboard_body_only
            if include_keyboard:
                from .key_paw import target_paws
                board=keyboard_board(skin,keyboard_codes,mouse_buttons,keyboard_demo,mouse_target)
                im=target_paws(im,skin,keyboard_codes,mouse_target,mouse_buttons,targets=paw_targets,board=board,mouse_mix=mouse_mix)
            elif keyboard_codes or mouse_buttons or mouse_target or paw_targets or mouse_mix:
                # Dynamic torso leans with real reach. Hit-test exactly that
                # body above the board, never the reaching arm over keycaps.
                from .key_paw import split_key_paws
                from .key_feedback import BOARD_TOP
                im,_=split_key_paws(im,skin,keyboard_codes,mouse_target,mouse_buttons,targets=paw_targets,mouse_mix=mouse_mix)
                alpha=im.getchannel('A');alpha.paste(0,(0,BOARD_TOP,CANVAS,CANVAS));im.putalpha(alpha)
            else:im=keyboard_body_only(im,skin,amount=0.,tap=0)
        if pose.flip:im=ImageOps.mirror(im)
        if pose.ledge and state=='feed':
            shifted=Image.new('RGBA',(CANVAS,CANVAS));shifted.alpha_composite(im,(0,61));im=shifted
    if angle:im=im.rotate(angle,Image.Resampling.BICUBIC,expand=False)
    scale=round(pose.scale*50)/50
    if scale!=1:
        size=max(1,round(CANVAS*scale))
        scaled=im.resize((size,size),Image.Resampling.LANCZOS)
        frame=Image.new('RGBA',(CANVAS,CANVAS))
        frame.alpha_composite(scaled,((CANVAS-size)//2,(CANVAS-size)//2));im=frame
    if pose.lift:
        frame=Image.new('RGBA',(CANVAS,CANVAS))
        frame.alpha_composite(im,(0,-round(pose.lift)));im=frame
    if pose.opacity<1:
        im=im.copy();im.putalpha(im.getchannel('A').point(lambda a:round(a*pose.opacity)))
    if pose.effect>0:
        # A tiny ring around the portal contact point, not a replacement sprite.
        ring=Image.new('RGBA',(CANVAS,CANVAS));d=ImageDraw.Draw(ring)
        radius=round(14+40*(1-pose.effect))
        c=CANVAS//2
        d.ellipse((c-radius,c-radius/3,c+radius,c+radius/3),outline=(114,221,239,round(205*pose.effect)),width=4)
        ring.alpha_composite(im);im=ring
    if include_habitat and getattr(pose,'tree',None) is not None:
        from .habitat import habitat_scene
        im=habitat_scene(skin,pose,im)
    return im
