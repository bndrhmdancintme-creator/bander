import json, numpy as np, sys
from scipy.io import wavfile
from scipy.signal import butter, sosfilt
SR=44100; DUR=float(sys.argv[5]); src=sys.argv[1]
cues=json.load(open(sys.argv[2]))
hits=[c["t"] for c in cues if c["sfx"]!="texture_swell"]
cues=[c for c in cues if c["sfx"]!="texture_swell" or min([abs(c["t"]-h) for h in hits]+[9])>0.8]
rng=np.random.default_rng(5)
ld=lambda p: wavfile.read(p)[1].astype(np.float32)
boom, whoosh = ld(f"{src}/sfx_boom.wav"), ld(f"{src}/sfx_whoosh.wav")
d=1.3; t=np.arange(int(SR*d))/SR
nz=sosfilt(butter(2,[400,3000],"band",fs=SR,output="sos"),rng.standard_normal(len(t)))
riser=(nz/np.abs(nz).max()*0.6+0.4*np.sin(2*np.pi*np.cumsum(180+420*(t/d)**2)/SR))*(t/d)**2.2*np.minimum(1,(d-t)/0.04)
d=0.45; t=np.arange(int(SR*d))/SR
tx=sosfilt(butter(2,[1500,7000],"band",fs=SR,output="sos"),rng.standard_normal(len(t)))
tex=tx/np.abs(tx).max()*(t/d)**1.5*np.minimum(1,(d-t)/0.03)
st=lambda x: np.stack([x,x],1).astype(np.float32)
fx=np.zeros((int(SR*DUR),2),np.float32)
def put(x,at,g):
    i=int(round(at*SR)); 
    if i<0: x=x[-i:]; i=0
    n=min(len(x),len(fx)-i); fx[i:i+n]+=x[:n]*g
gain={"sub_boom":0.42,"metal_whoosh":0.30,"riser":0.15,"texture_swell":0.10}
for c in cues:
    s=c["sfx"]; t0=c["t"]
    if s=="sub_boom": put(boom,t0+0.06,gain[s]); c["placed"]=round(t0+0.06,3)
    if s=="metal_whoosh": put(whoosh,t0+0.15-0.16,gain[s]); c["placed"]=round(t0+0.15,3); c["note"]="whoosh peak at mid-sweep"
    if s=="riser": put(st(riser),t0-1.3,gain[s]); c["placed"]=f"{t0-1.3:.3f}-{t0:.3f}"
    if s=="texture_swell": put(st(tex),t0-0.45+0.05,gain[s]); c["placed"]=f"{t0-0.40:.3f}-{t0+0.05:.3f}"
beats=json.load(open(sys.argv[6],encoding="utf-8"))
d5=5.0; tt=np.arange(int(SR*d5))/SR; sw=lambda f: 2*((tt*f)%1)-1
sv=sosfilt(butter(4,300,"low",fs=SR,output="sos"),sw(55)+sw(55.4)+0.6*sw(82.6)); sv=sv/np.abs(sv).max()*np.minimum(1,tt/0.6)*np.clip((d5-tt)/2.5,0,1)
for b in beats:
    if b["type"]=="C" and b["s"]<DUR: put(st(sv),b["s"],0.16); cues.append({"sfx":"climax_drone_swell","t":round(b["s"],3),"on":"Line 1 entry (anchor hold)","beat":b["l1"],"placed":round(b["s"],3)})
cues.sort(key=lambda c:c["t"])
wavfile.write(sys.argv[3],SR,fx)
# drone bed (ducked later by sidechain)
t=np.arange(int(SR*DUR))/SR; saw=lambda f: 2*((t*f)%1)-1
dr=sosfilt(butter(4,260,"low",fs=SR,output="sos"),saw(55)+saw(55.35)+0.6*saw(82.5))
dr=dr/np.abs(dr).max()*np.minimum(1,t/1.0)*np.clip((DUR-t)/1.0,0,1)
wavfile.write(sys.argv[4],SR,np.stack([dr,dr*0.96],1).astype(np.float32))
json.dump(cues,open(sys.argv[2],"w"),ensure_ascii=False,indent=1); print(json.dumps(cues,ensure_ascii=False,indent=1))
