"""Comparison from actual runtime renderer, not a macOS capture."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import sys
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from mochi.sprites import SKINS,sprite,compose_pose,window_occlusion
from mochi.engine import Gecko,Rect,Pose,Point,Mode
W,H=1300,1120
out=Image.new('RGB',(W,H),'#e4eee9');d=ImageDraw.Draw(out)
font='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
title=ImageFont.truetype(font,30,index=2);text=ImageFont.truetype(font,21,index=2);small=ImageFont.truetype(font,17,index=2)
d.text((30,18),'Mochi Gecko 0.14  |  更自然的小守宫比例',font=title,fill='#204943')
cols=[(205,'旧版闲置'),(420,'新版闲置'),(635,'打招呼'),(850,'新版进食'),(1065,'窗后探头')]
for x,label in cols:d.text((x+18,72),label,font=text,fill='#47665e')
names=('豹纹守宫','睫角守宫','非洲肥尾','盖勾亚','巨人守宫')
g=Gecko(Rect(0,0,1440,900),seed=30);g.set_mode(Mode.ROAM)
window=Rect(300,200,600,400);g.last_window=window;g.path=g._make_path(window)
g.progress=g.path.nearest(Point(600,162));q,a=g.path.at(g.progress);g.attached=True;g.pose=Pose(q,'idle',a);g._begin_peek(q)
for i in range(65):peek=g.update(1/45,30,window)
assert peek.state=='peek'
for i,(skin,name) in enumerate(zip(SKINS,names)):
 y=112+i*192
 d.rounded_rectangle((18,y,W-18,y+180),radius=14,fill='#f8faf7')
 d.text((30,y+18),name,font=text,fill='#284941')
 d.text((30,y+51),skin,font=small,fill='#617a71')
 for j,im in enumerate([sprite(skin,'idle',0),compose_pose(skin,Pose(Point(0,0),'idle'),0),
        compose_pose(skin,Pose(Point(0,0),'wave',phase=.5),0),
        compose_pose(skin,Pose(Point(0,0),'feed',phase=.39),0),
        window_occlusion(compose_pose(skin,peek,1),peek,window)]):
  x=cols[j][0]
  if j<4:
   crop=im.crop((64,4,320,204)).resize((203,159),Image.Resampling.LANCZOS)
   out.paste(crop,(x,y+10),crop)
  else:
   # World edge in texture space; cropping last reveal gives a useful close-up.
   edge=round(192+(window.y-peek.point.y)*384/224)
   crop=im.crop((64,edge-135,320,edge+10)).resize((203,115),Image.Resampling.LANCZOS)
   out.paste(crop,(x,y+20),crop)
   d.rectangle((x,y+127,x+203,y+157),fill='#d0dfdb')
d.text((26,H-35),'实际程序渲染 · 旧版原画对照 · 不是 Mac 屏幕录制',font=small,fill='#54736a')
out.save(ROOT.parent/'Mochi-v0.14-Proportions.jpg',quality=94)
