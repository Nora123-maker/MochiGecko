"""Developer-only registration of original authored action keyframes.
Generate a small local motion field; NumPy/SciPy are only used to prepare
assets. The macOS runtime uses Pillow and the precomputed JSON field.
"""
from pathlib import Path
import sys,json
import numpy as np
from scipy.ndimage import uniform_filter,gaussian_filter
from PIL import Image
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
from mochi.sprites import SKINS,sprite,files

def features(im,box):
    a=np.array(im.crop(box).resize(((box[2]-box[0])//2,(box[3]-box[1])//2),Image.Resampling.BILINEAR),dtype=np.float32)/255
    alpha=a[:,:,3]
    gray=(.299*a[:,:,0]+.587*a[:,:,1]+.114*a[:,:,2])*alpha
    return np.stack((gray,alpha*.78),axis=-1)

def shift(a,dx,dy):
    b=np.zeros_like(a)
    h,w=a.shape[:2]
    # b[y,x]=a[y+dy,x+dx]
    x0=max(0,-dx);x1=min(w,w-dx);y0=max(0,-dy);y1=min(h,h-dy)
    b[y0:y1,x0:x1]=a[y0+dy:y1+dy,x0+dx:x1+dx]
    return b

def field(src,dst):
    h,w=src.shape[:2]
    score=np.full((h,w),np.inf,dtype=np.float32);vx=np.zeros((h,w),np.float32);vy=vx.copy()
    for dy in range(-4,5):
      for dx in range(-4,5):
        cmp=shift(dst,dx,dy)
        err=uniform_filter(np.square(src-cmp).sum(axis=-1),size=7)+.0008*(dx*dx+dy*dy)
        good=err<score;score[good]=err[good];vx[good]=dx;vy[good]=dy
    # Remove noisy per-pixel jumps; keep fine texture static unless there is
    # consistent local translation. Full-size displacement capped at 8 px.
    return np.stack((gaussian_filter(vx,1.7),gaussian_filter(vy,1.7)),axis=-1)*2

def record(skin,asset,i,j):
    a=sprite(skin,asset,i);b=sprite(skin,asset,j)
    aa=a.getbbox();bb=b.getbbox()
    l=max(0,min(aa[0],bb[0])-14);t=max(0,min(aa[1],bb[1])-14)
    r=min(384,max(aa[2],bb[2])+14);bottom=min(384,max(aa[3],bb[3])+14)
    r-= (r-l)%2;bottom-=(bottom-t)%2
    box=(l,t,r,bottom);fa=features(a,box);fb=features(b,box)
    f=field(fa,fb);g=field(fb,fa)
    # Bidirectional fields at a compact common grid.
    xs=list(range(l,r,12))+[r];ys=list(range(t,bottom,12))+[bottom]
    def grid(v):
        return [[ [round(float(n),1) for n in v[min(v.shape[0]-1,(y-t)//2),min(v.shape[1]-1,(x-l)//2)]] for x in xs] for y in ys]
    return [box,xs,ys,grid(f),grid(g)]

maps={}
for skin in SKINS:
    for asset,pairs in [('feed',[(i,i+1) for i in range(len(files(skin,'feed'))-1)]),
                        ('lick',[(0,2),(1,2),(2,3)]),('hunt',[(0,1),(1,2),(2,3)])]:
        for i,j in pairs:maps['%s/%s/%s/%s'%(skin,asset,i,j)]=record(skin,asset,i,j)
    print(skin,'registered',flush=True)
target=ROOT/'mochi'/'assets'/'tween_maps.json'
target.write_text(json.dumps(maps,separators=(',',':')))
print(target,len(maps),target.stat().st_size)
