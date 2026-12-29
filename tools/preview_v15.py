"""Side gait comparison rendered from the current and optional previous release.
Run: python tools/preview_v15.py /path/to/previous/MochiGecko
This is the actual puppet renderer, not macOS capture."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import sys,subprocess,importlib.util
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from mochi.skins import SKINS
from mochi.puppet import draw_puppet
from mochi.sprites import compose_pose
from mochi.engine import Pose,Point
baseline=Path(sys.argv[1])/'mochi' if len(sys.argv)>1 else None
if baseline and baseline.exists():
 spec=importlib.util.spec_from_file_location('mochi_baseline',baseline/'__init__.py',submodule_search_locations=[str(baseline)])
 old=importlib.util.module_from_spec(spec);sys.modules['mochi_baseline']=old;spec.loader.exec_module(old)
 from mochi_baseline.puppet import draw_puppet as previous
 from mochi_baseline.sprites import compose_pose as previous_pose
else:
 previous=draw_puppet;previous_pose=compose_pose
FONT='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
title=ImageFont.truetype(FONT,27,index=2);label=ImageFont.truetype(FONT,19,index=2);small=ImageFont.truetype(FONT,15,index=2)
names=['豹纹守宫','睫角守宫','非洲肥尾','盖勾亚','巨人守宫']
W,H,fps=960,850,24
dst=ROOT.parent/'Mochi-v0.15-Crawl.mp4'
proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','-','-an','-c:v','libx264','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart',str(dst)],stdin=subprocess.PIPE)
# Actual phase-driven articulated renders; each frame uses identical engine
# phase and locomotion between previous/current.
phases=24
renders={}
for i,s in enumerate(SKINS):
 for m,renderer in enumerate((previous,draw_puppet)):
  for j in range(phases):
   p=renderer(s,j/phases,1.,0.,0.,0.).crop((28,70,356,196))
   renders[s,m,j]=p.resize((328,126),Image.Resampling.LANCZOS)
for n in range(fps*4):
 j=n%phases
 im=Image.new('RGB',(W,H),'#e6efea');d=ImageDraw.Draw(im)
 d.text((20,13),'Mochi Gecko 0.15  |  侧爬步态对比',font=title,fill='#25493e')
 d.text((280,56),'旧版',font=label,fill='#46655a')
 d.text((650,56),'新版',font=label,fill='#46655a')
 for i,(s,name) in enumerate(zip(SKINS,names)):
  y=90+i*145
  d.rounded_rectangle((12,y,W-12,y+137),radius=10,fill='#f7faf7')
  d.text((22,y+12),name,font=label,fill='#2b4b43')
  for m,x in enumerate((184,556)):
   pet=renders[s,m,j];im.paste(pet,(x,y+1),pet)
   # The branch top sits directly underneath the original foot support line.
   d.line((x+7,y+123,x+320,y+123),fill='#b9c7b7',width=2)
   for k in range(7):
    xx=x+int((k*52+j*(-52/phases))%316)
    d.line((xx,y+124,xx+6,y+128),fill='#d1ddcf',width=1)
 d.text((20,H-27),'实际程序渲染 · 同步阶段循环 · 非 Mac 屏幕录制',font=small,fill='#567169')
 proc.stdin.write(im.tobytes())
proc.stdin.close();assert proc.wait()==0
print(dst)
# Front eye comparison and side one-eye closeups.
o=Image.new('RGB',(1050,530),'#e5eeea');d=ImageDraw.Draw(o)
d.text((20,12),'Mochi Gecko 0.15  |  物种专属竖瞳',font=title,fill='#25493e')
for j,s in enumerate(('crested','gargoyle')):
 y=72+j*224
 d.rounded_rectangle((12,y,1038,y+215),radius=12,fill='#f7faf7')
 d.text((24,y+12),('睫角守宫' if j==0 else '盖勾亚'),font=label,fill='#25493e')
 for i,render in enumerate((previous_pose,compose_pose)):
  p=render(s,Pose(Point(0,0),'idle'),0).crop((94,15,277,197)).resize((183,182))
  x=150+i*200;o.paste(p,(x,y+28),p)
  d.text((x+50,y+4),('旧版' if i==0 else '新版'),font=small,fill='#486559')
 for i,render in enumerate((previous,draw_puppet)):
  p=render(s,.22,1.,0.,0.,0.).crop((218,95,320,172)).resize((220,166),Image.Resampling.LANCZOS)
  x=558+i*230;o.paste(p,(x,y+35),p)
  d.text((x+65,y+4),('旧侧面' if i==0 else '新侧面'),font=small,fill='#486559')
o.save(ROOT.parent/'Mochi-v0.15-Eyes.jpg',quality=94)
