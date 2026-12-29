"""Asset identities and compatible rig families.
Every species has its own original artwork; the family only specifies the
coordinate layout of the eye, limb and tail sockets.
"""
from pathlib import Path
ASSETS=Path(__file__).parent/'assets'
FAMILIES={'leopard':'leopard','crested':'crested','fat_tail':'leopard',
          'gargoyle':'crested','giant':'crested'}
CATALOG={
    'leopard':('Mochi · 雾蓝豹纹守宫',178,175,183),
    'crested':('Caramel · 焦糖睫角守宫',190,180,189),
    'fat_tail':('Pudding · 非洲肥尾守宫',178,175,183),
    'gargoyle':('Ember · 红黑盖勾亚守宫',190,180,189),
    'giant':('Moss · 巨人守宫',190,180,189),
}
def family(skin):
    return FAMILIES[skin]

def complete(skin):
    folder=ASSETS/skin
    return all((folder/sub/'00.png').is_file() for sub in ('idle','walk','typing','keyboard','affection','feed','lick','hunt','run','social','angry')) and all((folder/sub/name).is_file() for sub in ('puppet','crawler') for name in ('head.png','head_closed.png','torso.png','tail.png','front_upper.png','front_lower.png','hind_upper.png','hind_lower.png')) and all((folder/'keyboard_rig'/name).is_file() for name in ('upper.png','lower.png','paw.png')) and all((folder/'held'/name).is_file() for name in ('torso.png','front_upper.png','front_lower.png','hind_upper.png','hind_lower.png'))
SKINS={k:v for k,v in CATALOG.items() if complete(k)}
