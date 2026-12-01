"""Render README diagrams with Pillow. No network or generated product photography.

Run from the repository root: python docs/images/readme/generate_visuals.py
"""
from pathlib import Path
import math
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
BG, CARD, LINE = '#0B1420', '#142335', '#314456'
WHITE, MUTED, MINT, BLUE, AMBER = '#F2F7FB', '#B9C9D7', '#8BE7C4', '#8DBEFF', '#FFCA82'
FONT_ROOT = Path('C:/Windows/Fonts')

def font(size, bold=False):
    candidates = [FONT_ROOT / ('segoeuib.ttf' if bold else 'segoeui.ttf'),
                  Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf' if bold else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')]
    return ImageFont.truetype(str(next(p for p in candidates if p.exists())), size)

def canvas(h):
    im = Image.new('RGB', (1600, h), BG)
    return im, ImageDraw.Draw(im)

def text(d, xy, s, size=28, color=WHITE, bold=False):
    d.text(xy, s, font=font(size,bold), fill=color)

def lines(d, x, y, ss, size=27, color=MUTED, gap=39):
    for i,s in enumerate(ss): text(d,(x,y+i*gap),s,size,color)

def box(d, xy, fill=CARD, outline=LINE, radius=22):
    d.rounded_rectangle(xy,radius=radius,fill=fill,outline=outline,width=2)

def arrow(d,x1,y1,x2,y2,color=MINT):
    d.line((x1,y1,x2,y2),fill=color,width=4)
    a=math.atan2(y2-y1,x2-x1)
    d.polygon([(x2,y2),(x2-15*math.cos(a-.45),y2-15*math.sin(a-.45)),
               (x2-15*math.cos(a+.45),y2-15*math.sin(a+.45))], fill=color)

def header(d,kicker,title,sub):
    text(d,(64,35),kicker,23,MINT,True)
    text(d,(64,79),title,49,WHITE,True)
    text(d,(64,151),sub,27,MUTED)

def footer(d,y,s):
    d.line((64,y-16,1536,y-16),fill=LINE,width=2)
    text(d,(64,y),s,22,MUTED)

def hero():
    im,d=canvas(650)
    for x in range(1000,1600,40):d.line((x,0,x,650),fill='#101E2B')
    for y in range(0,650,40):d.line((1000,y,1600,y),fill='#101E2B')
    text(d,(64,43),'HEARVIS  /  ASSISTIVE WEARABLE RESEARCH',25,MINT,True)
    text(d,(60,105),'Sound, within sight.',79,WHITE,True)
    lines(d,64,223,['Vietnamese captions. Everyday sound cues.',
                      'A small display designed around the person wearing it.'],31,gap=47)
    # Schematic eyewear: a graphic symbol, not a rendering of the prototype.
    d.rounded_rectangle((1040,335,1225,440),30,outline=MINT,width=5)
    d.rounded_rectangle((1260,335,1445,440),30,outline=MINT,width=5)
    d.arc((1214,330,1271,380),180,360,fill=MINT,width=5)
    d.line((1045,350,998,308,970,308),fill=MINT,width=5)
    d.line((1440,350,1495,288,1530,288),fill=MINT,width=5)
    box(d,(1305,346,1432,399),fill='#203E42',outline=MINT,radius=8)
    text(d,(1321,359),'Aa ...',24,MINT,True)
    text(d,(1040,464),'Concept illustration',21,MUTED)
    for x,n,t,c in [(64,'01','Follow the conversation',MINT),(564,'02','Notice meaningful sounds',BLUE),(1064,'03','Choose what matters',AMBER)]:
        box(d,(x,535,x+472,611))
        text(d,(x+18,555),n,26,c,True); text(d,(x+67,555),t,25,WHITE,True)
    im.save(OUT/'hero.png')

def capabilities():
    im,d=canvas(830)
    header(d,'01 / THE EXPERIENCE','Six capabilities. One personal view.',
           'The mobile HearVis report describes these functions; enrollment features are optional.')
    data=[('01','Vietnamese captions',['Read short subtitle pages','while facing the speaker.'],MINT),
          ('02','Sound awareness',['See concise labels for','selected surrounding sounds.'],BLUE),
          ('03','Priority alerts',['Give an important event','space on the display.'],AMBER),
          ('04','Personal priorities',['Review and adjust what','deserves your attention.'],MINT),
          ('05','Familiar sounds',['Register a sound and name it:','your own doorbell, for example.'],BLUE),
          ('06','Familiar voices',['With consent, enroll a voice','and add a name to captions.'],AMBER)]
    for i,(n,t,ss,c) in enumerate(data):
        x=64+(i%3)*500; y=223+(i//3)*254
        box(d,(x,y,x+472,y+228)); text(d,(x+25,y+18),n,26,c,True)
        text(d,(x+25,y+66),t,31,WHITE,True); lines(d,x+25,y+122,ss,26,gap=37)
    footer(d,767,'Source: Vietnamese report, pp. 7-10. Functions shown here do not imply AI runs inside the glasses.')
    im.save(OUT/'capabilities.png')

def architectures():
    im,d=canvas(1000)
    header(d,'02 / TWO CONFIGURATIONS','Move the compute. Keep the visual interface.',
           'Both reports place recognition outside the glasses. The controller renders selected content.')
    text(d,(64,219),'MOBILE HEARVIS',28,MINT,True)
    text(d,(420,219),'Vietnamese report  /  no laptop to carry',26,MUTED)
    for x,t,ss in [(64,'Android phone',['Microphone + session controls','Audio up; selected text back']),
                   (608,'Server + online STT',['Python recognition + priority','DigitalOcean; Google vi-VN']),
                   (1152,'Glasses',['ESP32 + OLED','64 × 32 display'])]:
        w=488 if x<1152 else 384
        box(d,(x,285,x+w,446)); text(d,(x+24,305),t,31,WHITE,True);lines(d,x+24,361,ss,25,gap=36)
    arrow(d,556,350,601,350);arrow(d,601,387,556,387,BLUE)
    text(d,(570,464),'WebSocket / Internet',24,MUTED)
    # Selected text returns to the phone; the phone relays it over BLE.
    d.line((310,447,310,523,1335,523),fill=MINT,width=4)
    arrow(d,1335,523,1335,450)
    text(d,(665,533),'Phone to glasses / BLE',25,MINT,True)
    text(d,(64,606),'LAPTOP HEARSAFE',28,BLUE,True)
    text(d,(420,606),'English report  /  USB-connected research prototype',26,MUTED)
    for x,w,t,ss in [(64,660,'Laptop host',['Microphone, CED-Tiny, speech + priority','Vietnamese STT uses an online service']),
                     (1004,532,'Glasses',['ESP32-C3 validates serial frames','OLED renders captions, labels and alerts'])]:
        box(d,(x,673,x+w,170+673)); text(d,(x+24,695),t,32,WHITE,True);lines(d,x+24,754,ss,26,gap=38)
    arrow(d,739,752,990,752,BLUE);text(d,(760,785),'USB + CRC',25,BLUE,True)
    footer(d,923,'Sources: Vietnamese report, pp. 8-10; English report, pp. 5-8. Mobile does not mean offline.')
    im.save(OUT/'architectures.png')

def attention():
    im,d=canvas(654)
    header(d,'03 / DESIGNING FOR ATTENTION','A conversation can pause. It should have a way back.',
           'Illustrative sequence: selected priority events can interrupt ordinary content.')
    for x,n,title,display,ss,c in [
        (64,'01','Read','CAPTION',['Short subtitle pages','keep the text manageable.'],MINT),
        (564,'02','Notice','ALERT',['An accepted priority event','temporarily takes the display.'],AMBER),
        (1064,'03','Continue','CAPTION',['Return to content still valid,','or HOME when nothing remains.'],BLUE)]:
        box(d,(x,227,x+472,541));text(d,(x+22,245),n+'  /  '+title,30,c,True)
        box(d,(x+25,308,x+447,398),fill=BG,outline=c,radius=10)
        text(d,(x+54,328),display,35,c,True);lines(d,x+25,436,ss,25,gap=37)
    arrow(d,538,355,559,355);arrow(d,1038,355,1059,355)
    footer(d,590,'Conceptual storyboard, not an OLED capture. Sources: Vietnamese report, p. 8; English report, pp. 7-8.')
    im.save(OUT/'attention-flow.png')

if __name__=='__main__':
    hero();capabilities();architectures();attention()
    print('Rendered 4 README diagrams.')
