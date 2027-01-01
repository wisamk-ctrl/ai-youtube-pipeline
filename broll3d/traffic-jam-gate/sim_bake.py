# closed DEM loop -> balls.npz: POS[ball, frame 1..301, xy] (nan = not in the tray), NEXT[ball] = whose place it has taken at frame 301 (-1: gone)
import sys;sys.path.insert(0,'.')
import numpy as np
from sim_loop import rd
from scipy.optimize import linear_sum_assignment as LS
F=rd(f'sim/{sys.argv[1]}.bin');S,E=F[0],F[-1];n=len(S);K=n+6
P=np.full((K,301,2),np.nan)
for f,q in enumerate(F): P[q[:,0].astype(int),f]=q[:,1:]
D=np.hypot(E[:,None,1]-S[None,:,1],E[:,None,2]-S[None,:,2]);i,j=LS(D);NX=np.full(K,-1);NX[E[i,0].astype(int)]=j
print('closing error',D[i,j].max())
for a,b in zip(E[i,0].astype(int),j):
    w=np.clip((np.arange(301))/300,0,1);w=w*w*(3-2*w);ok=~np.isnan(P[a,:,0]);P[a,ok]+=w[ok,None]*(P[b,0]-P[a,300])[None]
mn=9e9
for f in range(301):
    q=P[~np.isnan(P[:,f,0]),f];d=np.hypot(*(q[:,None]-q[None]).transpose(2,0,1));np.fill_diagonal(d,99);mn=min(mn,d.min())
print('smallest centre distance over the loop (20 = touching)',mn)
np.savez_compressed('balls.npz',POS=P.astype(np.float32),NEXT=NX)
