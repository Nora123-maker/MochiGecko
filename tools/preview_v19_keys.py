"""Actual current geometry driven by a fixed, public demonstration sequence."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from math import sin,pi
import sys,subprocess
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from mochi.sprites import compose_pose
from mochi.engine import Pose,Point
from mochi.key_feedback import PawMotion, MOUSE_ANCHOR
from mochi.key_paw import key_targets,rest_targets
W,H,fps=1260,400,24
FONT='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
title=ImageFont.truetype(FONT,27,index=2);small=ImageFont.truetype(FONT,19,index=2);note=ImageFont.truetype(FONT,15,index=2)
dst=ROOT.parent/'Mochi-v0.19-Physical-Keys.mp4'
proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','-','-an','-c:v','libx264','-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',str(dst)],stdin=subprocess.PIPE)
skins=('leopard','crested','gargoyle');names=('豹纹','睫角','盖勾亚');motion={s:PawMotion() for s in skins}
for n in range(fps*7):
 t=n/fps
 if t<.50:codes=();buttons=();mouse=None;caption='待机，双爪放置'
 elif t<1.7:codes=(0,);buttons=();mouse=None;caption='实际 A 键位'
 elif t<3.5:codes=(36,);buttons=();mouse=None;caption='长按 Enter，保持同一个目标'
 elif t<4.7:codes=(0,36);buttons=();mouse=None;caption='A + Enter 两个真实位置'
 elif t<6.4:codes=(0,) if t>5.8 else ();buttons=('LMB',) if t<5.8 else ('RMB',);mouse=(MOUSE_ANCHOR[0]+5*sin(t*7),MOUSE_ANCHOR[1]+3*sin(t*5));caption='实际鼠标位移与按键'
 else:codes=();buttons=();mouse=None;caption='释放后回到休息点'
 frame=Image.new('RGB',(W,H),'#e4eee8');d=ImageDraw.Draw(frame)
 d.text((18,12),'Mochi Gecko 0.19  |  '+caption,font=title,fill='#294d42')
 for i,s in enumerate(skins):
  x=i*420
  d.rounded_rectangle((x+8,60,x+412,H-34),radius=12,fill='#f8fbf8')
  d.text((x+18,70),names[i],font=small,fill='#497060')
  targets=motion[s].seek(s,key_targets(codes,mouse,buttons),rest_targets(s),t)
  pet=compose_pose(s,Pose(Point(0,0),'keyboard'),t,keyboard_codes=codes,mouse_buttons=buttons,
                   keyboard_demo=True,mouse_target=mouse,paw_targets=targets)
  crop=pet.crop((22,0,374,260)).resize((360,266),Image.Resampling.LANCZOS)
  frame.paste(crop,(x+25,92),crop)
 d.text((20,H-26),'固定演示键序列 · 爪子实时目标插值与原始关节贴图 · 不读取硬件按键 · 非 Mac 屏幕录制',font=note,fill='#567b69')
 proc.stdin.write(frame.tobytes())
proc.stdin.close();assert proc.wait()==0
print(dst)
