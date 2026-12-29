"""Actual texture-locked action and habitat rendering (silent visual preview)."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from math import sin,pi
import sys,subprocess
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from mochi.sprites import SKINS,compose_pose
from mochi.engine import Pose,Point,Rect,Gecko
W,H,fps=1280,380,30
dst=ROOT.parent/'Mochi-v0.13-motion.mp4'
proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','-','-an','-c:v','libx264','-crf','19','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',str(dst)],stdin=subprocess.PIPE)
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';title=ImageFont.truetype(font,24);small=ImageFont.truetype(font,15)
names=('Mochi · Leopard','Caramel · Crested','Pudding · Fat-tail','Ember · Gargoyle','Moss · Giant')
g=Gecko(Rect(0,0,800,600),seed=42);g.pose=Pose(Point(400,300),'idle');g.habitat_now()
base=g.tree_base;g.pose=Pose(Point(base.x-46,base.y-8),'idle')
for n in range(round(10.4*fps)):
 t=n/fps
 frame=Image.new('RGBA',(W,H),'#dce9e5');draw=ImageDraw.Draw(frame)
 if t<2:mode='FEED / Two seconds, original coat markings'
 elif t<3:mode='HUNT / Quick snap'
 elif t<4.3:mode='MOOD / Local expression, same forehead and body'
 elif t<6.1:mode='GROOM / Pause and tail flick, normal crawl proportions'
 else:mode='HABITAT / Climb, close eyes and rest'
 draw.text((16,12),'MOCHI GECKO 0.13  |  '+mode,font=title,fill='#264549')
 if t>=6.1:tree_pose=g.update(1/fps,270,mouse=None)
 for i,(s,name) in enumerate(zip(SKINS,names)):
  x=i*256;y=56
  draw.rounded_rectangle((x+5,y,x+251,H-24),radius=12,fill='#f5f8f5')
  draw.text((x+15,y+12),name,font=small,fill='#426367')
  if t<2:pose=Pose(Point(0,0),'feed',phase=t/2)
  elif t<3:pose=Pose(Point(0,0),'hunt',phase=(t-2))
  elif t<4.3:pose=Pose(Point(0,0),'angry',phase=(t-3)/6)
  elif t<6.1:pose=Pose(Point(0,0),'groom',phase=(t-4.3)/1.8,profile=True,ledge='window',locomotion=0)
  else:pose=tree_pose
  p=compose_pose(s,pose,t).resize((216,216),Image.Resampling.LANCZOS)
  if t>=6.1:
   # Fixed desktop view, not a camera tracking the moving pet.
   dx=(pose.point.x-base.x)*216/224;dy=(pose.point.y-(base.y-40))*216/224
  else:dx=dy=0
  frame.alpha_composite(p,(round(x+128-108+dx),round(230-108+dy)))
 draw=ImageDraw.Draw(frame);draw.text((16,H-21),'Actual runtime renderer · no macOS screen recording',font=small,fill='#496c70')
 proc.stdin.write(frame.convert('RGB').tobytes())
proc.stdin.close();assert proc.wait()==0
print(dst)
