# Closes the ball simulation into a loop. Build: gcc -O3 -march=native -ffast-math -DMU=20.0 -DRI_=9.0 -DPINDN=10 -DBK=1.5 -DGX=2500 -DAM=1500.0 -DKTM=400.0 -DAMP=1700 sim_dem.c -o sim/dem -lm
# Run: mkdir sim; python3 sim_loop.py 101 103 86 10 ; then sim_bake.py r102 (both need scipy). The scene needs only balls.npz.
import numpy as np,subprocess,sys,math
from scipy.optimize import linear_sum_assignment as LS
W,YB,B=107.,245.,6
def rd(p):
    d=np.fromfile(p,np.float32);i=0;F=[]
    while i<len(d): n=int(d[i]);F.append(d[i+1:i+1+3*n].reshape(n,3));i+=1+3*n
    return F
def run(seed,n0,warm,tag):
    print(seed,subprocess.run(['sim/dem','s',str(seed),str(W),str(n0),str(warm),str(YB),f'sim/{tag}.s0'],capture_output=True,text=True).stdout.strip())
    d=np.fromfile(f'sim/{tag}.s0');S=d[1:].reshape(-1,2);n=len(S);fx=[str(round((W-14)*(2*((k*.618+seed*.137)%1)-1),2)) for k in range(B)]
    tg='-';best=None
    last=None
    for it in range(7):
        r=subprocess.run(['sim/dem','loop',f'sim/{tag}.s0',tg,str(W),str(YB),str(B),*fx,f'sim/{tag}.bin'],capture_output=True,text=True).stdout.strip()
        F=rd(f'sim/{tag}.bin');E=F[-1]
        if len(E)!=n: print(' ',it,r,'n',len(E),n); break
        D=np.hypot(E[:,None,1]-S[None,:,0],E[:,None,2]-S[None,:,1]);i,j=LS(D**1.5);m=D[i,j]
        V=S[j,1]>-150; print(' ',it,r,'vis %.3f'%m[V].max(),'max %.3f mean %.3f fixed %d'%(m.max(),m.mean(),(E[i,0]==j).sum()),flush=True)
        best=m.max() if r.startswith('1'*B) else None
        if m.max()<.15: break
        if last is not None and abs(last-m.max())<1e-3: break
        last=m.max(); T=np.full((n+B,2),1e9); T[E[i,0].astype(int)]=S[j]; T.tofile(f'sim/{tag}.t'); tg=f'sim/{tag}.t'
        for k in range(B):
            if T[n+k,1]<1e8: fx[k]=str(round(float(np.clip(T[n+k,0],-W+11,W-11)),2))
    import os,shutil
    if best is None or best>.5:
        for e in ('s0','t','bin'):
            if os.path.exists(f'sim/{tag}.{e}'): os.remove(f'sim/{tag}.{e}')
    return best
if __name__=='__main__':
    for s in range(int(sys.argv[1]),int(sys.argv[2])): print('BEST',s,run(s,int(sys.argv[3]),int(sys.argv[4]),f'r{s}'),flush=True)
