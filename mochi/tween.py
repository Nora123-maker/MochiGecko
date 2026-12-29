"""Motion-compensated interpolation of authored sprite keyframes.
Only Pillow is needed at runtime. The small checked-in motion field was
prepared from original art; no live model or network dependency.
"""
from functools import lru_cache
from pathlib import Path
import json
from PIL import Image
MAP_PATH=Path(__file__).parent/'assets'/'tween_maps.json'

@lru_cache(maxsize=1)
def maps():
    if not MAP_PATH.is_file():return {}
    return json.loads(MAP_PATH.read_text())

def _warp(im,record,grid,amount):
    if amount<=0:return im
    box,xs,ys,_,_=record;l,t,r,b=box
    points=[[(x-amount*grid[j][i][0],y-amount*grid[j][i][1]) for i,x in enumerate(xs)] for j,y in enumerate(ys)]
    mesh=[((x-l,y-t,x1-l,y1-t),(*points[j][i],*points[j+1][i],*points[j+1][i+1],*points[j][i+1]))
        for j,(y,y1) in enumerate(zip(ys,ys[1:])) for i,(x,x1) in enumerate(zip(xs,xs[1:]))]
    patch=im.transform((r-l,b-t),Image.Transform.MESH,mesh,Image.Resampling.BILINEAR)
    result=im.copy();result.paste(patch,(l,t));return result

def tween(a,b,skin,asset,i,j,t):
    """Flow both frames toward the same intermediate geometry, then blend
    in premultiplied space. A static bowl or planted feet stay registered,
    while a moving head/tongue follows a continuous trajectory."""
    if t<=0:return a
    if t>=1:return b
    record=maps().get(f'{skin}/{asset}/{min(i,j)}/{max(i,j)}')
    if record is not None:
        f,g=record[3],record[4]
        if i>j:f,g=g,f
        a=_warp(a,record,f,t);b=_warp(b,record,g,1-t)
    return Image.blend(a.convert('RGBa'),b.convert('RGBa'),t).convert('RGBA')
