"""Visual comparison of the five species, from actual runtime sprite art.
Argument is path to earlier round-pupil release. No photographs embedded."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import sys,importlib.util
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from mochi.skins import SKINS
from mochi.sprites import compose_pose
from mochi.engine import Pose,Point
from mochi.puppet import part
baseline=Path(sys.argv[1])/'mochi'
spec=importlib.util.spec_from_file_location('mochi_baseline',baseline/'__init__.py',submodule_search_locations=[str(baseline)])
old=importlib.util.module_from_spec(spec);sys.modules['mochi_baseline']=old;spec.loader.exec_module(old)
from mochi_baseline.sprites import compose_pose as old_pose
FONT='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
title=ImageFont.truetype(FONT,29,index=2);label=ImageFont.truetype(FONT,20,index=2);small=ImageFont.truetype(FONT,15,index=2)
W,H=1120,1070
im=Image.new('RGB',(W,H),'#e3eee8');draw=ImageDraw.Draw(im)
draw.text((20,12),'Mochi Gecko 0.16  |  五个物种，不同瞳孔',font=title,fill='#254b40')
for x,txt in [(210,'旧圆瞳版'),(400,'新版竖瞳'),(595,'正面局部'),(865,'侧面局部')]:draw.text((x,65),txt,font=label,fill='#4b675d')
names=[('豹纹守宫','平滑细长竖瞳'),('睫角守宫','轻微分叶竖瞳'),('非洲肥尾','较饱满椭圆竖瞳'),('盖勾亚','窄而锐利竖瞳'),('巨人守宫','不规则窄竖瞳')]
for i,(s,(name,desc)) in enumerate(zip(SKINS,names)):
 y=108+i*184
 draw.rounded_rectangle((12,y,W-12,y+175),radius=12,fill='#f9fbf8')
 draw.text((22,y+18),name,font=label,fill='#284b42')
 draw.text((22,y+49),desc,font=small,fill='#53756c')
 pose=Pose(Point(0,0),'idle')
 before=old_pose(s,pose,0);after=compose_pose(s,pose,0)
 for x,t in ((205,before),(395,after)):
  crop=t.crop((78,3,306,200)).resize((181,157),Image.Resampling.LANCZOS)
  im.paste(crop,(x,y+7),crop)
 face=after.crop((102,20,252,143)).resize((185,152),Image.Resampling.LANCZOS)
 im.paste(face,(611,y+12),face)
 head=part(s,'head').copy()
 # Enlarge small one-eye local texture at its original aspect ratio.
 factor=min(218/head.width,151/head.height)
 head=head.resize((round(head.width*factor),round(head.height*factor)),Image.Resampling.LANCZOS)
 im.paste(head,(855+(218-head.width)//2,y+(175-head.height)//2),head)
draw.text((22,H-29),'真实形态参考 · 中等光照的艺术化比例 · 原始皮肤局部编辑 · 实际程序渲染',font=small,fill='#567369')
im.save(ROOT.parent/'Mochi-v0.16-Eyes.jpg',quality=95)
