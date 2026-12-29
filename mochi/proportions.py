"""One smaller, neck-anchored head for each front-facing costume.

Art remains the original coat. The central face receives a consistent affine scale;
its silhouette joins continuously into the unscaled neck and body. No generative frames,
global morphs or reshaping of the tail, paws or keyboard.
"""
from functools import lru_cache
from PIL import Image, ImageFilter
from .rig import polygon_mask, smooth, SIZE

# Keep the original natural side/dorsal rigs unchanged. Front views get a
# little less chibi: 14–18% smaller head relative to the same body.
HEAD_SCALE = {'leopard':.84, 'crested':.86, 'fat_tail':.84,
              'gargoyle':.85, 'giant':.82}
# Front source artwork has each distinct neck line manually traced.
IDLE={
 'leopard':((174,136),[(80,25),(236,25),(241,77),(239,104),(232,118),(220,130),(199,138),(170,140),(145,137),(121,130),(108,118),(98,101),(89,75)]),
 'crested':((176,131),[(78,0),(254,0),(262,60),(255,95),(245,112),(227,126),(205,132),(174,134),(145,129),(122,117),(104,105),(93,82)]),
 'fat_tail':((171,138),[(78,28),(238,28),(245,78),(242,106),(234,123),(212,136),(185,142),(152,141),(128,134),(107,123),(94,106),(85,80)]),
 'gargoyle':((177,123),[(80,0),(249,0),(256,55),(255,89),(245,105),(227,120),(208,126),(174,129),(147,124),(121,115),(103,101),(92,76)]),
 'giant':((184,124),[(79,0),(267,0),(274,61),(270,91),(259,108),(237,122),(213,129),(174,131),(147,126),(123,115),(104,102),(89,77)]),
}
# Source baselines differ for the keyboard and authored greeting/sleep poses.
# Transform the traced contour vertically to their actual jaw position.
# (dx, dy, width ratio); sleeping head is flatter and sits across its paws.
KEYBOARD={'leopard':(3,-9,1.02),'crested':(2,-6,.98),'fat_tail':(6,-12,1.00),'gargoyle':(1,-7,1.00),'giant':(-1,-7,.98)}
SOCIAL={
 'leopard':[(0,-14,1.),(0,-12,.99),(-3,37,1.),(-7,38,1.)],
 'crested':[(0,-7,.97),(0,-6,.96),(-1,39,.93),(-3,40,.92)],
 'fat_tail':[(0,-10,.99),(0,-11,.98),(-5,41,.99),(-8,41,.98)],
 'gargoyle':[(0,0,.97),(0,0,.97),(-1,44,.97),(-2,45,.94)],
 'giant':[(0,0,.97),(0,0,.97),(-4,42,.97),(-8,44,.94)],
}

def contour(skin,state='idle',idx=0,offset=(0,0)):
    pivot,poly=IDLE[skin]
    dx,dy,w=(0,0,1)
    if state=='keyboard':dx,dy,w=KEYBOARD[skin]
    elif state=='social':dx,dy,w=SOCIAL[skin][idx]
    dx+=offset[0];dy+=offset[1]
    x,y=pivot
    return (x+dx,y+dy),tuple((round(x+(a-x)*w+dx),round(b+dy)) for a,b in poly)

def scaled_point(point,pivot,scale):
    return tuple(p+(v-p)*scale for v,p in zip(point,pivot))

def resize_layer(im,pivot,scale):
    if scale==1:return im
    x,y=pivot
    # Transform a transparent crop, not the body artwork. Uniform scaling
    # preserves the shape of eyes, spots, and stripes throughout the action.
    return im.transform(im.size,Image.Transform.AFFINE,
        (1/scale,0,x*(1-1/scale),0,1/scale,y*(1-1/scale)),
        Image.Resampling.BICUBIC)

@lru_cache(maxsize=192)
def _mesh(skin,state,idx,scale,offset):
    pivot,poly=contour(skin,state,idx,offset)
    if scale is None:scale=HEAD_SCALE[skin]
    if state=='social' and idx<2:scale=min(.91,scale+.05)
    if state=='social' and idx>=2:scale=max(.89,scale)
    px,py=pivot
    # Inverse mesh: scale the front face uniformly, join it continuously to
    # adjacent shoulder/tail texture. No moving cutout can leave holes.
    mask=polygon_mask(poly).filter(ImageFilter.GaussianBlur(8))
    # Source head contour covers the actual face, with smooth falloff only
    # around the perimeter. Sample weight at the unscaled head coordinate.
    pix=mask.load()
    l=max(0,min(x for x,y in poly)-24);r=min(SIZE,max(x for x,y in poly)+24)
    t=max(0,min(y for x,y in poly)-24);b=min(SIZE,max(y for x,y in poly)+24)
    def src(x,y):
        sx=px+(x-px)/scale;sy=py+(y-py)/scale
        # Weight interior at output coordinate, including a little outward
        # transition to erase the larger old silhouette instead of doubling it.
        w=pix[max(0,min(SIZE-1,round(x))),max(0,min(SIZE-1,round(y)))]/255.
        # Jaw stays at the same height; taper last 12px of neck join.
        if y>py-6:w*=smooth((py+12-y)/18)
        return x+(sx-x)*w,y+(sy-y)*w
    xs=list(range(l,r,3))+[r];ys=list(range(t,b,3))+[b]
    vertices=[[src(x,y) for x in xs] for y in ys]
    mesh=[((x-l,y-t,xx-l,yy-t),(*vertices[j][i],*vertices[j+1][i],*vertices[j+1][i+1],*vertices[j][i+1]))
          for j,(y,yy) in enumerate(zip(ys,ys[1:])) for i,(x,xx) in enumerate(zip(xs,xs[1:]))]
    return (l,t,r,b),mesh

@lru_cache(maxsize=96)
def _right_mesh(skin,state,idx,scale,offset,left_cutoff):
    (l,t,r,b),mesh=_mesh(skin,state,idx,scale,offset)
    selected=[(q,p) for q,p in mesh if q[2]+l>left_cutoff]
    if not selected:return None
    # Start on an existing cell boundary. Retaining each original cell and
    # its source coordinates makes the right side byte-identical to the full
    # head transform rather than resampling/approximating the mesh.
    x0=min(q[0] for q,p in selected)
    return (l+x0,t,r,b),[((a-x0,c,d-x0,e),p) for (a,c,d,e),p in selected]

def compact_head_right(im,skin,state='idle',idx=0,scale=None,offset=(0,0),left_cutoff=219):
    """Only transform the mesh cells visible to a tail-side composite.

    Pixels right of the cutoff exactly match compact_head(). Left pixels
    intentionally remain authored; callers mask them with static front art.
    """
    selected=_right_mesh(skin,state,idx,scale,tuple(round(v) for v in offset),left_cutoff)
    if selected is None:return im
    (l,t,r,b),mesh=selected
    result=im.copy()
    result.paste(im.transform((r-l,b-t),Image.Transform.MESH,mesh,Image.Resampling.BILINEAR),(l,t))
    return result

def compact_head(im,skin,state='idle',idx=0,scale=None,offset=(0,0)):
    """Change proportions once per pose, with a continuous neck join."""
    (l,t,r,b),mesh=_mesh(skin,state,idx,scale,tuple(round(v) for v in offset))
    result=im.copy()
    result.paste(im.transform((r-l,b-t),Image.Transform.MESH,mesh,Image.Resampling.BILINEAR),(l,t))
    return result
