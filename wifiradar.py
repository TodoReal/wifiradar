#!/usr/bin/env python3
import signal, curses, json, math, os, shutil, statistics, subprocess, tempfile, threading, time, wave, struct
from collections import deque
stop=threading.Event(); lock=threading.Lock(); state={'r':None,'seq':0,'ok':0,'band':0,'heading':None,'ht':0,'net':None}; sound=True

def wifi():
    while not stop.is_set():
        r=None; band=0; net=None
        try:
            o=json.loads(subprocess.check_output(['termux-wifi-connectioninfo'],timeout=7,stderr=subprocess.DEVNULL)); v=int(o['rssi'])
            if -110<=v<0 and o.get('supplicant_state')=='COMPLETED':
                r=v; band=int(o.get('frequency_mhz',0)); net=(o.get('ssid'),o.get('bssid'),band)
        except (ValueError,KeyError,OSError,subprocess.SubprocessError,TypeError): pass
        with lock: state.update(r=r,band=band,net=net,seq=state['seq']+1,ok=state['ok']+int(r is not None),wt=time.monotonic())
        stop.wait(.5)

def audio(path):
    last=None; started=0
    while not stop.is_set():
        with lock: r=state['r']; fresh=time.monotonic()-state.get('wt',0)<8
        level=max(0,min(7,(r+90)//10)) if sound and r is not None and fresh else None
        if level!=last or (level is not None and time.monotonic()-started>3):
            try:
                cmd=['termux-media-player','stop'] if level is None else ['termux-media-player','play',path[level]]
                subprocess.run(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=4)
                last=level; started=time.monotonic()
            except (OSError,subprocess.SubprocessError): pass
        stop.wait(.3)

children=[]
class StepDetector:
    def __init__(self):
        self.base=None; self.low=False; self.last=-100.; self.count=0
    def feed(self, values, now):
        mag=math.sqrt(sum(float(v)**2 for v in values[:3]))
        if self.base is None: self.base=mag
        self.base=.96*self.base+.04*mag
        d=mag-self.base
        if d<-.35: self.low=True
        if self.low and d>.35:
            self.low=False
            if now-self.last>=.32:
                self.last=now; self.count+=1
        return self.count

def sensors():
    # One persistent subscription; parse consecutive JSON objects, not a single document.
    decoder=json.JSONDecoder(); detector=StepDetector()
    while not stop.is_set():
        p=None; buf=''
        try:
            p=subprocess.Popen(['termux-sensor','-s','orientation,lsm6dso_acc','-d','100','-n','100'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            children.append(p)
            import selectors
            with selectors.DefaultSelector() as sel:
                sel.register(p.stdout,selectors.EVENT_READ,'out')
                sel.register(p.stderr,selectors.EVENT_READ,'err')
                last=time.monotonic()
                while not stop.is_set():
                    if time.monotonic()-last>20: raise TimeoutError('Sin datos de sensores')
                    for event,_ in sel.select(.5):
                        data=os.read(event.fileobj.fileno(),4096)
                        if not data: raise EOFError('Renovando sensores')
                        if event.data=='err':
                            with lock: state['sensor_error']=data.decode(errors='replace').strip()[-100:]
                            continue
                        buf+=data.decode(errors='replace')
                        while True:
                            buf=buf.lstrip()
                            if not buf: break
                            try: obj,end=decoder.raw_decode(buf)
                            except ValueError:
                                if len(buf)>65536: raise ValueError('Salida no JSON')
                                break
                            buf=buf[end:]
                            now=time.monotonic()
                            try:
                                values=obj['lsm6dso_acc']['values']
                                if len(values)>=3 and all(math.isfinite(float(v)) for v in values[:3]):
                                    count=detector.feed(values,now)
                                    with lock: state.update(steps=count,st=now)
                                    last=now
                            except (KeyError,TypeError,ValueError): pass
                            for name,key,stamp in [('orientation','heading','ht'),]:
                                try: v=float(obj[name]['values'][0])
                                except (KeyError,TypeError,ValueError,IndexError): continue
                                if math.isfinite(v):
                                    last=time.monotonic()
                                    with lock: state.update({key:v,stamp:last,'sensor_error':''})
        except (OSError,ValueError,EOFError,TimeoutError) as e:
            with lock: state['sensor_error']=str(e)
        finally:
            if p is not None:
                if p.poll() is None:
                    p.terminate()
                    try: p.wait(timeout=2)
                    except subprocess.TimeoutExpired: p.kill(); p.wait()
                if p in children: children.remove(p)
        stop.wait(.1)

def main(scr):
    global sound
    try: curses.curs_set(0)
    except curses.error: pass
    scr.timeout(90); curses.start_color(); curses.use_default_colors()
    for i,c in enumerate((curses.COLOR_GREEN,curses.COLOR_YELLOW,curses.COLOR_RED,curses.COLOR_CYAN),1): curses.init_pair(i,c,-1)
    hist=deque(maxlen=30); marks=[]; best=None; seq=-1; net=None; trend=''; smooth=None
    x=y=0.; last=None; headings=deque(); points={}; uncertain=False; moved=0; lastmove=0.; target=None; lastst=0
    def put(y,s,c=1):
        h,w=scr.getmaxyx()
        if y<h-1:
            try: scr.addnstr(y,max(0,(w-len(s))//2),s,w-1,curses.color_pair(c)|curses.A_BOLD)
            except curses.error: pass
    while not stop.is_set():
        k=scr.getch()
        if k in (ord('q'),ord('Q')): break
        if k in (ord('b'),ord('B')): sound=not sound
        if k in (ord('r'),ord('R')): hist.clear(); marks.clear(); best=None; smooth=None; points.clear(); x=y=0.; last=None; headings.clear(); uncertain=False; moved=0; lastmove=0.; lastst=0
        with lock: s=state.copy()
        now=time.monotonic(); heading=s['heading'] if now-s['ht']<8 else None
        if heading is not None: headings.append((now,heading))
        while headings and now-headings[0][0]>5: headings.popleft()
        count=s.get('steps')
        if count is not None and s.get('st')!=lastst:
            lastst=s['st']
            if last is None: last=count
            delta=count-last; last=count
            if delta<0: headings.clear()
            if delta>0:
                moved+=int(delta); lastmove=now
                if heading is not None and delta<=3:
                    x+=delta*math.sin(math.radians(heading)); y+=delta*math.cos(math.radians(heading))
                else:
                    # Keep signal history, but discard spatial anchors after ambiguous motion.
                    uncertain=True
        r=s['r'] if time.monotonic()-s.get('wt',0)<8 else None
        if s['seq']!=seq:
            seq=s['seq']
            if r is not None and s['net']!=net: hist.clear(); marks.clear(); best=None; smooth=None; net=s['net']; points.clear()
            if r is not None:
                hist.append(r); marks[:]=sorted(set(marks+[r]),reverse=True)[:3]; best=r if best is None else max(best,r); smooth=statistics.median(list(hist)[-3:])
                if heading is not None and count is not None and now-s.get("st",0)<8 and now-lastmove>=.5 and not uncertain:
                    cell=(round(x/3)*3,round(y/3)*3)
                    old=points.get(cell)
                    if old is None or smooth>old[2]: points[cell]=(x,y,int(smooth))
        zones=sorted(points.values(),key=lambda p:p[2],reverse=True)[:3]
        target=zones[0] if zones and not uncertain else None
        distance=math.hypot(target[0]-x,target[1]-y) if target else 0
        bearing=math.degrees(math.atan2(target[0]-x,target[1]-y))%360 if target else 0
        relative=(bearing-heading+180)%360-180 if heading is not None else 0
        scr.erase(); h,w=scr.getmaxyx(); put(0,'TODOREAL WiFi Radar v1.0'); put(1,f'LECTURAS: {s["ok"]} | {time.strftime("%H:%M:%S")}',4)
        if r is None: put(4,'Sin lectura WiFi: reintentando',2)
        else:
            level=max(0,min(100,round((r+90)*100/65))); color=1 if r>=-60 else 2 if r>=-75 else 3
            put(3,f'{r} dBm  |  '+('FUERTE' if color==1 else 'MEDIA' if color==2 else 'DEBIL'),color)
            n=max(4,min(30,w-5)); filled=round(n*level/100); put(4,'['+'#'*filled+'.'*(n-filled)+']',color)
            if h>=19 and w>=24:
                rh=min(21,h-14); rw=min(w-2,2*rh+1,53)
                cy=(rh-1)/2; cx=(rw-1)/2; radius=min(cy,cx/2)-.5
                phase=time.monotonic()*1.8%(2*math.pi)
                def pixel(y,x,ch,attr):
                    try: scr.addstr(6+y,(w-rw)//2+x,ch,attr)
                    except curses.error: pass
                for gy in range(rh):
                    for gx in range(rw):
                        dx=(gx-cx)/2; dy=gy-cy; dist=math.hypot(dx,dy)
                        if dist>radius+.35: continue
                        ang=math.atan2(dx,-dy)%(2*math.pi)
                        trail=(phase-ang)%(2*math.pi)
                        ring=any(abs(dist-radius*f)<.32 for f in (.25,.5,.75,1))
                        grid=abs(dx)<.3 or abs(dy)<.3 or (gx%8==0 and gy%3==0)
                        ch='·' if ring or grid else ' '
                        attr=curses.color_pair(1)|curses.A_DIM
                        if trail<.65: ch='▒' if trail<.15 else '░'; attr=curses.color_pair(1)
                        if ring: ch='•'; attr=curses.color_pair(1)|curses.A_BOLD
                        pixel(gy,gx,ch,attr)
                pixel(round(cy),round(cx),'▣',curses.color_pair(4)|curses.A_BOLD)
                # North-up map, centered on the current estimated position.
                scale=max(1.,max((math.hypot(px-x,py-y) for px,py,v in zones),default=0)/max(1,radius-1))
                if not uncertain:
                    for px,py,v in reversed(zones):
                        xx=round(cx+2*(px-x)/scale); yy=round(cy-(py-y)/scale)
                        if abs(xx-cx)<2 and abs(yy-cy)<1: yy=max(0,yy-1)
                        label='●'+str(v); xx=max(0,min(rw-len(label),xx))
                        gap=v-r
                        pixel(yy,xx,label,curses.color_pair(3 if gap>=15 else 2 if gap>=6 else 1)|curses.A_BOLD)
                if heading is not None:
                    a=math.radians(heading); xx=round(cx+4*math.sin(a)); yy=round(cy-2*math.cos(a))
                    pixel(yy,xx,'↑↗→↘↓↙←↖'[round(heading/45)%8],curses.color_pair(4)|curses.A_BOLD)
                pixel(round(cy),round(cx),'▣',curses.color_pair(4)|curses.A_BOLD)
                row=6+rh
            else: row=6
            put(row,'TOP: '+' / '.join(map(str,marks))+' dBm',4)
            row+=1
            if len(hist)>=6:
                a=statistics.median(list(hist)[-3:]); b=statistics.median(list(hist)[-6:-3]); d=a-b
                msg='MEJORA: sigue probando' if d>=3 else 'EMPEORA: prueba volver' if d<=-3 else ('EXCELENTE: buena zona' if r>=-45 else 'ESTABLE: prueba otro rumbo'); tc=1 if d>=3 else 3 if d<=-3 else 2
            else: msg='Camina despacio y espera'; tc=4
            if uncertain: msg='Mapa incierto: R para recalibrar'; tc=2
            elif heading is None or count is None or now-s.get('st',0)>12:
                pass  # Keep RSSI guidance while sensors recover.
            elif target is None: msg='Explora despacio: buscando puntos'; tc=4
            elif distance<3: msg='Buena zona' if r>=target[2]-5 else 'Explora: la senal ha bajado'; tc=1 if r>=target[2]-5 else 3
            elif abs(relative)<30: msg='↑ Avanza recto hacia mejor zona'; tc=1
            elif abs(relative)>150: msg='↓ Da media vuelta'; tc=2
            else: msg='→ Gira a la derecha' if relative>0 else '← Gira a la izquierda'; tc=2
            put(row,msg,tc); put(row+1,f'Pasos: {moved} | Mejor: {best} dBm'); put(row+2,('Brujula: OK' if heading is not None else 'Brujula: ...')+' | '+('Acelerom.: OK' if count is not None and now-s.get('st',0)<12 else 'Acelerom.: ...'),4)
        if s.get('sensor_error') and (heading is None or count is None): put(h-5,s['sensor_error'],2)
        put(h-3,'B: sonido | R: reiniciar'); put(h-2,'Q: salir | rojo: perdida >=15 dB'); scr.refresh()

def on_signal(signum, frame):
    stop.set()

def run():
    for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(sig,on_signal)
    if not shutil.which('termux-sensor') or not shutil.which('termux-wifi-connectioninfo') or not shutil.which('termux-media-player'):
        print('Instala termux-api: pkg install termux-api'); return
    shared=os.path.expanduser('~/storage/downloads')
    if not os.path.isdir(shared): print('Ejecuta termux-setup-storage primero.'); return
    with tempfile.TemporaryDirectory(prefix='todoreal-radar-',dir=shared) as tmp:
        paths=[]
        for interval in (2.4,1.9,1.5,1.1,.8,.55,.36,.22):
            path=os.path.realpath(os.path.join(tmp,str(len(paths))+'.wav'))
            rate=16000; period=round(interval*rate)
            tone=b''.join(struct.pack('<h',int(11000*math.sin(2*math.pi*950*i/rate)*min(1,i/160,(1600-i)/160))) for i in range(1600))
            chunk=tone+b'\0\0'*(period-1600)
            with wave.open(path,'wb') as f:
                f.setparams((1,2,rate,0,'NONE','not compressed'))
                f.writeframes(chunk*math.ceil(4/interval))
            paths.append(path)
        threads=[threading.Thread(target=sensors,daemon=True),threading.Thread(target=wifi,daemon=True),threading.Thread(target=audio,args=(paths,),daemon=True)]
        for t in threads:t.start()
        try: curses.wrapper(main)
        except KeyboardInterrupt: pass
        finally:
            stop.set()
            for p in list(children):
                if p.poll() is None:
                    try: p.terminate()
                    except ProcessLookupError: pass
            for t in threads:t.join(timeout=8)
            try: subprocess.run(['termux-media-player','stop'],timeout=3,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            except (OSError,subprocess.SubprocessError): pass
if __name__=='__main__':run()
