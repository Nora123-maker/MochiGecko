"""Render v0.12's actual runtime animation; no desktop/real-user capture."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from math import sin,pi
import sys,subprocess
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from mochi.sprites import SKINS,compose_pose
from mochi.engine import Pose,Point
W,H,fps=1280,410,30
dst=ROOT.parent/'Mochi-v0.12-motion.mp4'
p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','-','-an','-c:v','libx264','-crf','19','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',str(dst)],stdin=subprocess.PIPE)
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
title=ImageFont.truetype(font,25);small=ImageFont.truetype(font,16)
names=('Mochi · Leopard','Caramel · Crested','Pudding · Fat-tail','Ember · Gargoyle','Moss · Giant')
for n in range(round(12.6*fps)):
 t=n/fps
 out=Image.new('RGBA',(W,H),'#dce9e5');draw=ImageDraw.Draw(out)
 if t<3:mode='CLIMB  /  Four-beat planted-foot walk'
 elif t<6.6:mode='FEED  /  Twelve original poses + motion-compensated in-betweens'
 else:mode='MOOD  /  Frown, blink, tail and automatic calm'
 draw.text((16,12),'MOCHI GECKO 0.12  |  '+mode,font=title,fill='#264549')
 for i,(skin,name) in enumerate(zip(SKINS,names)):
  x=i*256;y=59
  draw.rounded_rectangle((x+5,y,x+251,H-25),radius=12,fill='#f5f8f5')
  draw.text((x+15,y+12),name,font=small,fill='#426367')
  if t<3:
   center=Point(x+76+t*32,203);phase=t*32/30
   pose=Pose(center,'walk',ledge='window',profile=True,side_gait=phase%1,gait=phase%1,locomotion=.7,tail=.32*sin(t*4.6+i*.2),tail_tip=.36*sin(t*6-i*.2))
   draw.rounded_rectangle((x+12,241,x+244,257),radius=6,fill='#acc9bf')
  elif t<6.6:
   center=Point(x+128,273);pose=Pose(center,'feed',phase=(t-3)/3.6)
  else:
   center=Point(x+128,273);phase=min(1.,(t-6.6)/6);pose=Pose(center,'angry',phase=phase)
  im=compose_pose(skin,pose,t).resize((224,224),Image.Resampling.LANCZOS)
  out.alpha_composite(im,(round(center.x-112),round(center.y-112)))
 draw=ImageDraw.Draw(out);draw.text((16,H-21),'Actual Python renderer preview · No macOS screen recording',font=small,fill='#496c70')
 p.stdin.write(out.convert('RGB').tobytes())
p.stdin.close();assert p.wait()==0
print(dst)
