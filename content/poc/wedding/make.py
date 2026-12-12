import sys, subprocess
from pathlib import Path
sys.path.insert(0, r"D:/Project/vdio-generator/tools")
import media, parallax
W = Path(__file__).parent; I = W/"images"; B = W/"build"; B.mkdir(exist_ok=True)
FONTS = r"D\:/Project/vdio-generator/shared/fonts"
GRADE = "eq=contrast=1.04:saturation=1.08:gamma=1.02,colorbalance=rs=0.03:gs=0.01:bs=-0.03:rm=0.02:bm=-0.02"
def run(a): subprocess.run(["ffmpeg","-y","-loglevel","error",*a],check=True,cwd=B)
HEAD = """[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: N,Charm,{n},&H00FFFFFF,&H00FFFFFF,&H00303030,&H80000000,1,0,0,0,100,100,0,0,1,1.5,3,2,40,40,{mv},1
Style: T,Mali,{t},&H00FFFFFF,&H00FFFFFF,&H00303030,&H80000000,0,0,0,0,100,100,2,0,1,1.5,2,2,40,40,{mv2},1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
# --- post 4:5
ass = B/"post.ass"
ass.write_text(HEAD.format(w=1080,h=1350,n=110,t=40,mv=150,mv2=85)+
 "Dialogue: 0,0:00:00.00,0:00:05.00,N,,0,0,0,,Min & Num\n"
 "Dialogue: 0,0:00:00.00,0:00:05.00,T,,0,0,0,,ยินดีด้วยนะ · 28.11.2026\n",encoding="utf-8")
run(["-i",str(I/"1.jpg"),"-vf",f"scale=1080:-1,crop=1080:1350:0:300,{GRADE},"
 "drawbox=x=0:y=950:w=1080:h=400:color=black@0.25:t=fill,"
 f"subtitles={ass.name}:fontsdir=.","-frames:v","1",str(W/"min-num-post.jpg")])
# --- reel
order=[("2.jpg",4),("3.jpg",3.5),("1.jpg",4),("5.jpg",3.5),("4.jpg",5)]
clips=[]
for k,(f,d) in enumerate(order):
    parallax.ensure_depth(I/f); o=B/f"c{k}.mp4"
    parallax.render_parallax(I/f,d,o,1080,1920,30,variant=k,post_vf=GRADE,zoom=0.08,pan=0.025)
    clips.append((o,d))
X=0.6; inputs=[]; fc=""; prev="0:v"; t=0
for k,(o,d) in enumerate(clips): inputs+=["-i",str(o)]
for k in range(1,len(clips)):
    t+=clips[k-1][1]-X; fc+=f"[{prev}][{k}:v]xfade=transition=fade:duration={X}:offset={t:.2f}[x{k}];"; prev=f"x{k}"
total=t+clips[-1][1]
def ts(s): return f"0:00:{s:05.2f}"
lines=[(0.3,3.6,"T","เคยเป็นแค่สองคน เดินข้างกัน"),(3.6,6.7,"T","วันนี้ ตัดสินใจจะเดินด้วยกันไปตลอด"),
 (7.0,10.3,"T","ขอให้รักกันแบบนี้ ทุก ๆ วันนะ"),(10.6,13.6,"T","วันที่ดอกไม้ก็ยังดูอิจฉา 🤍".replace(" 🤍","")),
 (14.0,total,"N","Min & Num"),(14.4,total,"T","Happy Wedding · 28.11.2026")]
ass=B/"reel.ass"
ass.write_text(HEAD.format(w=1080,h=1920,n=140,t=58,mv=520,mv2=420)+"".join(
 f"Dialogue: 0,{ts(a)},{ts(b)},{s},,0,0,0,,{{\fad(400,400)}}{x}\n" for a,b,s,x in lines),encoding="utf-8")
fc+=f"[{prev}]subtitles={ass.name}:fontsdir=.,fade=t=out:st={total-0.8:.2f}:d=0.8,format=yuv420p[v]"
run([*inputs,"-filter_complex",fc,"-map","[v]","-r","30","-c:v","libx264","-crf","18","-preset","medium","-movflags","+faststart",str(W/"min-num-reel.mp4")])
print("done",total)
