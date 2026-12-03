import numpy as np, math
from scipy import signal
FS=48000; C=256; F1,F2=250,4000
W=np.geomspace(20,20000,4000)
def fr_fir(h): return signal.freqz(h,worN=W,fs=FS)[1]
def fr_sos(s): return signal.sosfreqz(s,worN=W,fs=FS)[1]
def q(h,f=17): return np.round(np.asarray(h)*2**f)/2**f
def spread(s):
    # move the overall gain so every section has unity peak gain (as G06 did)
    s=np.array(s,float); w=np.geomspace(10,23900,3000)
    for r in s:
        g=np.max(abs(signal.sosfreqz(r[None],worN=w,fs=FS)[1])); r[:3]/=g
    tot=np.max(abs(signal.sosfreqz(s,worN=w,fs=FS)[1])); s[-1,:3]/=tot
    return s
QF=16
def qsos(s,f=None):
    f=QF if f is None else f
    s=spread(s); return np.round(s*2**f)/2**f
dB=lambda x:20*np.log10(np.maximum(abs(x),1e-12))
def at(H,f): return H[np.argmin(abs(W-f))]
def cross(Ha,Hb,fc):  # |Ha|=|Hb| searched within one octave of fc
    m=(W>fc/2)&(W<fc*2); d=dB(Ha[m])-dB(Hb[m]); i=np.where(np.diff(np.sign(d))!=0)[0]; return W[m][i[0]] if len(i) else float('nan')
def kai(N,fc,As=60): return signal.firwin(N,fc,window=("kaiser",signal.kaiser_beta(As)),fs=FS)
def rmz(N,fp,fs_,As=60,rp=0.5):
    g=10**(rp/20); dp=(g-1)/(g+1); ds=10**(-As/20)
    return signal.remez(N,[0,fp,fs_,FS/2],[1,0],weight=[1,dp/ds],fs=FS,maxiter=500)
def rmz_bp(N,As=60,rp=0.5):
    g=10**(rp/20); dp=(g-1)/(g+1); ds=10**(-As/20)
    return signal.remez(N,[0,125,375,3750,4250,FS/2],[0,1,0],weight=[dp/ds,1,dp/ds],fs=FS,maxiter=500)
def rmz_hp(N,As=60,rp=0.5):
    g=10**(rp/20); dp=(g-1)/(g+1); ds=10**(-As/20)
    return signal.remez(N,[0,3750,4250,FS/2],[0,1],weight=[dp/ds,1],fs=FS,maxiter=500)

rows=[]
def fir_comp(name,hL,hH):
    N=len(hL); D=(N-1)//2
    L=fr_fir(q(hL)); H=fr_fir(q(hH)); z=np.exp(-1j*2*np.pi*W/FS*D)
    B,M,T=L,H-L,z-H
    uniq=(N+1)//2
    return dict(name=name,B=B,M=M,T=T,mults=2*uniq,dsp=2*math.ceil(uniq/C),lat=D/FS*1e3,linphase="có",
                mem=f"{N}x24b + {2*uniq}x18b",qok="Q1.17 ok")
def fir_par(name,hL,hB,hH):
    N=len(hL); D=(N-1)//2
    B,M,T=fr_fir(q(hL)),fr_fir(q(hB)),fr_fir(q(hH)); uniq=(N+1)//2
    return dict(name=name,B=B,M=M,T=T,mults=3*uniq,dsp=3*math.ceil(uniq/C),lat=D/FS*1e3,linphase="có",
                mem=f"{N}x24b + {3*uniq}x18b",qok="Q1.17 ok")
def stable(s): return all(np.all(abs(np.roots(r[3:]))<1) for r in s)
def iir_info(sos_list):
    ok=all(stable(qsos(s)) for s in sos_list)
    # worst response error at Q2.16 vs float, in each band passband region
    err=max(np.max(abs(dB(fr_sos(qsos(s)))-dB(fr_sos(s)))[dB(fr_sos(s))>-20]) for s in sos_list)
    for f in range(16,31):
        e2=max(np.max(abs(dB(fr_sos(qsos(s,f)))-dB(fr_sos(s)))[dB(fr_sos(s))>-20]) for s in sos_list)
        if e2<0.1 and all(stable(qsos(s,f)) for s in sos_list): break
    return ok,err,f
    return ok,err
def gd_ms(Hc,f):
    ph=np.unwrap(np.angle(Hc)); g=-np.gradient(ph,2*np.pi*W/FS)/FS*1e3; return g[np.argmin(abs(W-f))]

# ---- FIR complementary
fir_comp_k353=fir_comp("FIR bù Kaiser N=353",kai(353,F1),kai(353,F2))
fir_comp_k511=fir_comp("FIR bù Kaiser N=511",kai(511,F1),kai(511,F2))
fir_comp_r455=fir_comp("FIR bù remez N=455 (125-375)",rmz(455,125,375),rmz(455,3750,4250))
def rmz_eq(N,fp,fs_): return signal.remez(N,[0,fp,fs_,FS/2],[1,0],fs=FS,maxiter=500)
fir_comp_e511=fir_comp("FIR bù remez đều N=511",rmz_eq(511,125,375),rmz_eq(511,3750,4250))
fir_comp_e503=fir_comp("FIR bù remez đều N=503/503",rmz_eq(503,125,375),rmz_eq(503,3750,4250))
def padN(h,N=503):
    o=np.zeros(N); k=(len(h)-1)//2; c=(N-1)//2; o[c-k:c+k+1]=h; return o
fir_comp_e503_49=fir_comp("FIR bù remez đều N=503/49 (chọn)",rmz_eq(503,125,375),padN(rmz_eq(49,2500,5500)))
fir_comp_e503_49["mults"]=252+25
fir_comp_e383=fir_comp("FIR bù remez đều N=383",rmz_eq(383,125,375),rmz_eq(383,3750,4250))
fir_comp_k255=fir_comp("FIR bù Kaiser N=255",kai(255,F1),kai(255,F2))
# ---- FIR parallel independent remez (LPF/BPF/HPF)
fp=fir_par("FIR song song remez N=455",rmz(455,125,375),rmz_bp(455),rmz_hp(455))
# ---- IIR parallel Butterworth (Group06 style, order 8 each)
lp=signal.butter(8,F1,'low',fs=FS,output='sos'); bp=signal.butter(4,[F1,F2],'band',fs=FS,output='sos'); hp=signal.butter(8,F2,'high',fs=FS,output='sos')
ip=dict(name="IIR song song Butterworth 8 (kiểu G06)",B=fr_sos(lp),M=fr_sos(bp),T=fr_sos(hp),mults=3*4*5,dsp=None,
        lat=gd_ms(fr_sos(lp),100),linphase="không",mem="~12 trạng thái",sos=[lp,bp,hp])
# ---- IIR Linkwitz-Riley crossover tree (LR4 / LR8), sum = allpass
def lr(order,fc):
    b=signal.butter(order//2,fc,'low',fs=FS,output='sos'); h=signal.butter(order//2,fc,'high',fs=FS,output='sos')
    return np.vstack([b,b]),np.vstack([h,h])
def lr_tree(order):
    lp1,hp1=lr(order,F1); lp2,hp2=lr(order,F2)
    LP1,HP1,LP2,HP2=map(fr_sos,(lp1,hp1,lp2,hp2))
    AP1=LP1+HP1 if order%4==0 else LP1-HP1
    B=LP2*LP1; M=LP2*(HP1 if order%4==0 else -HP1); T=HP2*AP1
    nb=len(lp1)
    mults=5*(4*nb)+5*(nb//1)  # 4 LR filters + allpass compensation (~order/2 biquads)
    return dict(name=f"IIR Linkwitz-Riley LR{order}",B=B,M=M,T=T,mults=mults,dsp=None,lat=gd_ms(B,100),
                linphase="không",mem="~"+str(2*(5*nb))+" trạng thái",sos=[lp1,hp1,lp2,hp2])
lr4=lr_tree(4); lr8=lr_tree(8)

cands=[fir_comp_k255,fir_comp_k353,fir_comp_r455,fir_comp_k511,fir_comp_e383,fir_comp_e503,fir_comp_e503_49,fir_comp_e511,fp,ip,lr4,lr8]
def gainset(c,gb,gm,gt): return 10**(gb/20)*c["B"]+10**(gm/20)*c["M"]+10**(gt/20)*c["T"]
print(f"{'phương án':40s}{'nhân/mẫu':>9}{'DSP':>5}{'trễ ms':>8}{'giao1':>7}{'giao2':>7}{'cách ly':>8}{'phẳng 0dB':>10}{'sai số +12/0/-12':>18}  pha tuyến tính, lượng tử")
for c in cands:
    if c["dsp"] is None: c["dsp"]=math.ceil(c["mults"]/C)
    if "sos" in c:
        ok,err,fneed=iir_info(c["sos"]); c["qok"]=f"Q2.16 lệch {err:.2f} dB; cần >= {fneed} bit phân số để lệch <0.1 dB"
    x1=cross(c["B"],c["M"],F1); x2=cross(c["M"],c["T"],F2)
    # isolation one octave away: bass @500, treble @2k, mid @125 and @8k
    iso=-max(dB(at(c["B"],500)),dB(at(c["T"],2000)),dB(at(c["M"],125)),dB(at(c["M"],8000)))
    flat=np.max(abs(dB(c["B"]+c["M"]+c["T"])))
    G=gainset(c,12,0,-12); tgt=np.where(W<F1,12,np.where(W<F2,0,-12))
    # error measured away from crossovers (outside half-octave around each)
    m=(abs(np.log2(W/F1))>0.5)&(abs(np.log2(W/F2))>0.5)
    e=np.max(abs(dB(G)[m]-tgt[m]))
    c.update(x1=x1,x2=x2,iso=iso,flat=flat,err=e)
    print(f"{c['name']:40s}{c['mults']:>9}{c['dsp']:>5}{c['lat']:>8.2f}{x1:>7.0f}{x2:>7.0f}{iso:>7.1f}dB{flat:>8.3f}dB{e:>15.2f}dB  {c['linphase']}, {c['qok']}")

import sys
from pathlib import Path
import spec_eq, plotstyle, matplotlib.pyplot as plt
out=spec_eq.OUT
out.mkdir(parents=True, exist_ok=True)
md=["| Phương án | Nhân/mẫu | DSP (folding 256) | Trễ (ms) | Giao Bass/Mid (Hz) | Giao Mid/Treble (Hz) | Cách ly 1 quãng tám (dB) | Lệch tổng khi gain 0 dB (dB) | Sai số khi +12/0/−12 dB (dB) | Pha tuyến tính |","|---|---|---|---|---|---|---|---|---|---|"]
for c in cands:
    md.append(f"| {c['name']} | {c['mults']} | {c['dsp']} | {c['lat']:.2f} | {c['x1']:.0f} | {c['x2']:.0f} | {c['iso']:.1f} | {c['flat']:.3f} | {c['err']:.2f} | {c['linphase']} |")
(out/"comparison_table.md").write_text("\n".join(md)+"\n",encoding="utf-8")
by={c["name"]:c for c in cands}
fig,ax=plt.subplots(1,2,figsize=(11,4.5))
for i,n in enumerate(("FIR bù remez đều N=503/49 (chọn)","IIR song song Butterworth 8 (kiểu G06)","FIR song song remez N=455")):
    x=by[n]; ax[0].semilogx(W,dB(x["B"]+x["M"]+x["T"]),color=plotstyle.SERIES[i],label=n)
ax[0].set_ylim(-60,10); ax[0].set_title("(a) tổng 3 band khi mọi gain = 0 dB",loc="left")
tgt=np.where(W<F1,12,np.where(W<F2,0,-12))
ax[1].semilogx(W,tgt,color=plotstyle.MASK,ls="--",lw=1,label="mục tiêu")
for i,n in enumerate(("FIR bù remez đều N=503/49 (chọn)","FIR bù Kaiser N=511","IIR Linkwitz-Riley LR4")):
    x=by[n]; ax[1].semilogx(W,dB(gainset(x,12,0,-12)),color=plotstyle.SERIES[i],label=n)
ax[1].set_ylim(-16,16); ax[1].set_title("(b) gain +12 / 0 / −12 dB",loc="left")
for a in ax:
    a.set_xlabel("tần số (Hz)"); a.set_xlim(20,20000)
    a.legend(loc="upper center",bbox_to_anchor=(0.5,-0.2),ncol=1,frameon=False)
ax[0].set_ylabel("|H| (dB)")
plotstyle.save(fig,out/"figures"/"eq_compare.png")
