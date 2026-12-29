"""Small continuous facial and tail animation for a six-second angry mood."""
from math import sin,pi,exp
from PIL import Image
from .rig import tail_layer,eye_patch,clamp
# Mouth controls are per-species and follow the existing original artwork.
MOUTHS={'leopard':(166,112),'crested':(176,104),'fat_tail':(169,112),
        'gargoyle':(172,98),'giant':(176,100)}

def mouth_bow(im,skin,amount):
    """Local inverse warp of the authored mouth; not a drawn-on smile.
    Corners stay anchored as the little pout gently deepens or softens."""
    cx,cy=MOUTHS[skin];rx,ry=14,8
    l,t,r,b=cx-rx,cy-ry,cx+rx,cy+ry
    def source(x,y):
        wx=max(0.,1.-((x-cx)/rx)**2)**2
        wy=max(0.,1.-((y-cy)/ry)**2)**2
        return x,y-amount*wx*wy
    mesh=[]
    for y in range(t,b,2):
        yy=min(b,y+2)
        for x in range(l,r,2):
            xx=min(r,x+2)
            mesh.append(((x-l,y-t,xx-l,yy-t),(*source(x,y),*source(x,yy),*source(xx,yy),*source(xx,y))))
    patch=im.transform((r-l,b-t),Image.Transform.MESH,mesh,Image.Resampling.BILINEAR)
    out=im.copy();out.paste(patch,(l,t));return out

def angry_life(im,skin,phase,closed):
    seconds=phase*6.
    intensity=1-.48*phase
    # An irritated tail twitch, two blinks and a subtly changing frown.
    im=tail_layer(im,skin,'idle',.32*intensity*sin(seconds*5.1),.38*intensity*sin(seconds*7.-.4))
    im=mouth_bow(im,skin,1.65*intensity*sin(seconds*3.1+.6))
    blink=max(exp(-((seconds-1.35)/.11)**2),exp(-((seconds-3.95)/.13)**2))
    if blink>.09:im=eye_patch(im,closed,skin,'idle',min(1.,blink))
    return im
