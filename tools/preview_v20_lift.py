"""Render the actual production held/dizzy compositor driven by LiftGesture."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from math import sin,pi
from PIL import Image,ImageDraw,ImageFont
from mochi.held_pet import held_pet,dizzy_pet,held_anchor
from mochi.drag_anim import LiftGesture
from mochi.engine import Point
from mochi.skins import SKINS
import subprocess
OUT=ROOT.parent
skins=list(SKINS);fps=24;W=5*224;H=252
gesture=LiftGesture();gesture.engage(Point(0,0),0)
release=46/fps
frames=[];was_shaken=False;selected=[]
for n in range(96):
 t=n/fps
 if t<release:
  x=0 if t<.55 else 35*sin((t-.55)*2*pi*6.0)
  y=0 if t<.55 else 12*sin((t-.55)*2*pi*4.5)
  gesture.move(Point(x,y),t)
  channels=gesture.sample(t)
  was_shaken=gesture.shaken
  stage='Holding' if t<.55 else 'Gentle rapid pointer shake'
 elif n==round(release*fps):
  gesture.release(t)
  s=gesture.settle_sample(t);channels=s[0] if s else None
  stage='Releasing'
 else:
  s=gesture.settle_sample(t);channels=s[0] if s else None
  stage='Recovering'
 dizzy=gesture.dizzy_phase(t) if t>=release else None
 if dizzy is not None:stage='Dizzy: rotating pupils and stars'
 canvas=Image.new('RGB',(W,H),'#284851')
 d=ImageDraw.Draw(canvas)
 for col,skin in enumerate(skins):
  panel=Image.new('RGBA',(224,224),'#bacfd2' if col%2==0 else '#d3d1be')
  if dizzy is not None:im=dizzy_pet(skin,dizzy)
  elif channels is not None:im=held_pet(skin,*channels)
  else:im=held_pet(skin,0,0,0,0,0)
  im=im.resize((224,224),Image.Resampling.LANCZOS)
  panel.alpha_composite(im)
  pd=ImageDraw.Draw(panel)
  pd.text((6,7),skin,fill='#223943')
  if t<release:
   # Small drag location marker at fixed head grip. Only a thin ring so it
   # does not hide eyes/crest, and not part of actual pet artwork.
   q=held_anchor(skin);gx,gy=q[0]*224/384,q[1]*224/384
   pd.ellipse((gx-3,gy-3,gx+3,gy+3),outline='#ffffff',width=1)
  canvas.paste(panel.convert('RGB'),(col*224,28))
 d.text((8,7),stage+'  |  native 224 pt panel',fill='#e5f0ef')
 frames.append(canvas)
 if n in (0,12,24,38,55,65,81):selected.append(canvas.copy())
assert was_shaken, 'Gesture simulation failed to induce dizziness'
# Real-time 24 fps preview with no interpolation.
mp=OUT/'Mochi-v0.20-Physical-Lift.mp4'
proc=subprocess.Popen(['ffmpeg','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','-','-an','-c:v','libx264','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart',str(mp)],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
for fr in frames:proc.stdin.write(fr.tobytes())
proc.stdin.close();assert proc.wait()==0
sheet=Image.new('RGB',(W,H*len(selected)),'#b9ced1')
for i,fr in enumerate(selected):sheet.paste(fr,(0,i*H))
sheet.save(OUT/'Mochi-v0.20-Lift-Sequence.jpg',quality=90)
print(mp, 'real LiftGesture sequence; shake detected')
