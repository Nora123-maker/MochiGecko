"""Idle and lift/dizzy demo from actual runtime art; no Mac screen capture."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from math import sin,pi
import sys,subprocess
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from mochi.sprites import compose_pose,SKINS
from mochi.engine import Pose,Point
from mochi.held_pet import held_pet,dizzy_pet,held_anchor
from mochi.rig import smooth
W,H,fps=1280,366,24
FONT='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
title=ImageFont.truetype(FONT,26,index=2);small=ImageFont.truetype(FONT,18,index=2);note=ImageFont.truetype(FONT,15,index=2)
dst=ROOT.parent/'Mochi-v0.17-Idle-and-Lift.mp4'
proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','-','-an','-c:v','libx264','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart',str(dst)],stdin=subprocess.PIPE)
scenes=[('idle_scan',2.5,'环顾四周'),('idle_stretch',2.,'伸爪伸懒腰'),('idle_eye',1.8,'地栖眨眼 / 树栖舔眼'),('idle_tail',2.8,'抱尾梳理'),('held',1.7,'提起 · 四肢自然垂下'),('dizzy',1.15,'轻晃后头晕 · 恢复')]
names=('豹纹','睫角','非洲肥尾','盖勾亚','巨人')
for state,duration,label in scenes:
 nframes=round(duration*fps)
 for n in range(nframes):
  p=n/max(1,nframes-1)
  frame=Image.new('RGB',(W,H),'#e5efe9');d=ImageDraw.Draw(frame)
  d.text((19,12),'Mochi Gecko 0.17  |  '+label,font=title,fill='#254a3e')
  for i,(s,name) in enumerate(zip(SKINS,names)):
   x=i*256
   d.rounded_rectangle((x+8,59,x+248,H-37),radius=12,fill='#f7faf7')
   d.text((x+19,71),name,font=small,fill='#4d6c5e')
   if state=='held':
    lift=smooth(p/.23)
    sway=.65*sin(p*2*pi)*smooth(p/.2)
    pet=held_pet(s,lift,sway,-.55*sin(p*2*pi+.4),p*2,0.)
   elif state=='dizzy':pet=dizzy_pet(s,p)
   else:pet=compose_pose(s,Pose(Point(0,0),state,phase=p),0)
   crop=pet.crop((54,0,330,242)).resize((228,200),Image.Resampling.LANCZOS)
   frame.paste(crop,(x+14,103),crop)
  d.text((19,H-28),'实际程序渲染 · 固定情景预览 · 非 Mac 屏幕录制',font=note,fill='#59796b')
  proc.stdin.write(frame.tobytes())
proc.stdin.close();assert proc.wait()==0
print(dst)
