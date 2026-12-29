"""Decorative small resting surfaces. One shared geometric perch anchor.
Images are original transparent props. The native renderer puts each habitat
in its own fixed, click-through panel; simulated previews can composite it.
"""
from functools import lru_cache
from pathlib import Path
from PIL import Image,ImageEnhance
ASSETS=Path(__file__).parent/'assets'
# file, displayed width (texture pixels), original perch coordinate
HABITATS={
    'leopard':('habitat_rock.png',202,(179,25)),
    'fat_tail':('habitat_rock.png',202,(179,25)), # terrestrial moist hide
    'crested':('habitat_vine.png',218,(255,82)),
    'gargoyle':('tree.png',218,(255,18)),
    'giant':('habitat_vine.png',218,(255,82)),
}
@lru_cache(maxsize=5)
def habitat_asset(skin):
    name,width,perch=HABITATS[skin]
    im=Image.open(ASSETS/name).convert('RGBA')
    factor=width/im.width
    im=im.resize((width,round(im.height*factor)),Image.Resampling.LANCZOS)
    if skin=='fat_tail':
        # A darker, humid-looking rock hide for this terrestrial species.
        im=ImageEnhance.Color(im).enhance(.76)
        im=ImageEnhance.Brightness(im).enhance(.88)
    return im,(perch[0]*factor,perch[1]*factor)

def habitat_placement(skin,tree,panel_size=224):
    """Absolute top-left and dimensions in world points, independent of
    the animal's movement or pixel rounding. One immutable perch anchor."""
    im,perch=habitat_asset(skin)
    scale=panel_size/384
    return (tree.x-perch[0]*scale,tree.y-40-perch[1]*scale,im.width*scale,im.height*scale)

def habitat_scene(skin,pose,gecko):
    tree=getattr(pose,'tree',None)
    if tree is None:return gecko
    im,perch=habitat_asset(skin)
    # All species share the same logical fixed perch forty screen pts above
    # the tree anchor, independent of the art's actual bottom padding.
    scale=384/224
    x=192+(tree.x-pose.point.x)*scale
    y=192+(tree.y-40-pose.point.y)*scale
    result=Image.new('RGBA',gecko.size)
    result.alpha_composite(im,(round(x-perch[0]),round(y-perch[1])))
    result.alpha_composite(gecko)
    return result
