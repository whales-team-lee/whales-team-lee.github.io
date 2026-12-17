"""기본 사이드패널 슈트 옆 라인 폭 맞추기 (2026-12-18 사용자 요청, V72)
받은 그림(V13)은 동작마다 옆 라인 폭이 달라 손동작·걷기 때 좁아 보임 → 서기와 같은 폭으로 넓히고, 앞모습은 겨드랑이까지 올림.
- 바꾸는 것은 basic_<칸>_panel.webp 13장뿐 (OK·브이·하트·인사 2, 앞 걷기 4, 뒤 걷기 4). 옆모습·앉기·서기는 그대로
- build_basic_suit.py 를 다시 돌린 뒤 반드시 이어서 한 번 돌릴 것. 받은 그림(처음 폭)에서 시작해야 하므로 두 번 돌리지 말 것
사용: PYTHONPATH=<Pillow·numpy> python3 tools/widen_basic_panel.py
"""
import os, json, numpy as np
from PIL import Image
R = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'char2') + '/'
def al(p):return np.array(Image.open(p).convert('RGBA')).astype(float)[:,:,3]/255
def edges(A):
    """줄마다 왼쪽·오른쪽 패널의 바깥 끝과 폭 (없으면 nan). 폭은 부드러운 가장자리까지 더한 값"""
    H,W=A.shape;m=W/2;r=np.full((H,4),np.nan)
    for y in range(H):
        for s,(a,b) in enumerate(((0,int(m)),(int(m),W))):
            x=np.where(A[y,a:b]>.5)[0]
            if len(x)<3:continue
            x=x+a;lo,hi=x.min(),x.max()
            r[y,s*2]=lo if s==0 else hi;r[y,s*2+1]=hi-lo+1
    return r
def smooth(v,n=9):
    i=np.arange(len(v));ok=~np.isnan(v)
    if ok.sum()<2:return v
    f=np.interp(i,i[ok],v[ok]);k=np.ones(n)/n;g=np.convolve(np.pad(f,n//2,mode='edge'),k,'valid')
    g[:i[ok][0]]=np.nan;g[i[ok][-1]+1:]=np.nan;return g
M=json.load(open(R+'meta.json'))
def clean(v,f,n):
    """골반 봉제선이 지나는 줄(발에서 312~348)은 빼고 이어서 부드럽게"""
    v=v.copy();d=f-np.arange(len(v));v[(d>312)&(d<348)]=np.nan;return smooth(v,n)
def widen(k,ref='standF_suit'):
    A=al(R+f'suit/basic_{k}_panel.webp');S=al(R+f'suit/basic_{k}.webp');B=al(R+f'suit/basic_{ref}_panel.webp');H,W=A.shape
    e,eb=edges(A),edges(B);fo,fb=M[k]['foot'],M[ref]['foot'];N=A.copy()
    for s in (0,1):
        wa=clean(e[:,s*2+1],fo,15);wb=clean(eb[:,s*2+1],fb,15);ow=clean(e[:,s*2],fo,5);sg=1 if s==0 else -1;top=np.where(~np.isnan(ow))[0][0]
        inn=np.full(H,np.nan)
        for y in range(H):
            yb=int(round(y-fo+fb))
            if np.isnan(wa[y]) or np.isnan(ow[y]) or not(0<=yb<len(wb)) or np.isnan(wb[yb]):continue
            t=min(1,(y-top)/70);t=t*t*(3-2*t);w=wa[y]+max(0,wb[yb]-wa[y])*t;inn[y]=ow[y]+sg*w  # 겨드랑이 쪽은 원래처럼 뾰족하게
        inn=smooth(inn,25);x=np.arange(W)  # 안쪽 선을 매끈하게
        for y in range(H):
            if np.isnan(inn[y]) or y<top+14:continue
            c=np.clip(inn[y]-x,0,1) if s==0 else np.clip(x-inn[y],0,1)
            c[(x<ow[y]-3) if s==0 else (x>ow[y]+3)]=0
            N[y]=np.maximum(N[y],c*S[y])
    return A,N
def walk(k,ref):
    """걷기: 손·팔이 가리는 쪽이 있어 바깥 끝은 건드리지 않고, 안쪽 선만 서기 폭만큼 안으로 옮김"""
    A=al(R+f'suit/basic_{k}_panel.webp');S=al(R+f'suit/basic_{k}.webp');B=al(R+f'suit/basic_{ref}_panel.webp');H,W=A.shape;N=A.copy()
    e,eb=edges(A),edges(B);fo,fb=M[k]['foot'],M[ref]['foot'];d=fo-np.arange(H)
    own=[clean(e[:,i],fo,15) for i in(1,3)];std=[clean(eb[:,i],fb,15) for i in(1,3)];both=np.nanmax(np.vstack([np.nan_to_num(own[0],nan=0),np.nan_to_num(own[1],nan=0)]),0)
    for s in(0,1):
        sg=1 if s==0 else -1;inn0=clean(e[:,s*2]+sg*e[:,s*2+1],fo,5);ok=np.where(~np.isnan(inn0))[0];top=ok[0];inn=np.full(H,np.nan)
        leg=np.nanmedian(own[s][(d<300)&(d>120)]);sl=np.nanmedian(std[s][(d<300)&(d>60)]) if H==len(std[s]) else np.nanmedian(std[s][fb-300:fb-60])
        for y in ok:
            yb=int(round(y-fo+fb));sw=std[s][yb] if 0<=yb<len(std[s]) else np.nan
            if d[y]<330:dl=max(0,(sl if np.isnan(sw) else sw)-max(own[s][y],leg*.8))
            else:dl=0 if np.isnan(sw) else max(0,sw-both[y])
            t=min(1,(y-top)/70);t=t*t*(3-2*t);inn[y]=inn0[y]+sg*dl*t
        inn=smooth(inn,21);x=np.arange(W)
        for y in ok:
            if y<top+14:continue  # 겨드랑이 끝은 원래 그대로
            g=13 if 296<d[y]<362 else 3  # 골반 봉제선 옆은 틈이 남지 않게 넉넉히 겹침
            a,b=(inn0[y]-g,inn[y]) if s==0 else (inn[y],inn0[y]+g)
            c=np.clip(b-x,0,1)*np.clip(x-a+1,0,1)
            N[y]=np.maximum(N[y],c*S[y])
    return A,N
def lum(k):
    b=np.array(Image.open(R+f'body/{k}.webp').convert('RGBA')).astype(float);return np.where(b[:,:,3]>128,b[:,:,:3]@[.2126,.7152,.0722],255)
def crease(k,A):
    """패널 위쪽 끝에서 겨드랑이 주름선(검은 선)을 따라 위로: {줄: 주름선 x} 를 왼쪽·오른쪽"""
    L=lum(k);H,W=A.shape;e=edges(A);out=[]
    for s in(0,1):
        fo=M[k]['foot'];d=fo-np.arange(H);ok=np.where(~np.isnan(e[:,s*2])&(d<425))[0];y=ok[0];x=e[y,s*2];sg=1 if s==0 else -1;tr={}
        # 바깥쪽 검은 선 찾기
        c=[int(x)-sg*i for i in range(-3,14)];c=[q for q in c if 0<=q<W and L[y,q]<40]
        if not c:out.append((y,{}));continue
        x=c[0];Y=y
        while Y>0:
            r=[q for q in range(int(x)-3,int(x)+4) if 0<=q<W and L[Y,q]<60]
            if not r:break
            run=[q for q in r];x=run[-1] if s==0 else run[0]   # 몸통 쪽 끝
            tr[Y]=x;Y-=1
        out.append((y,tr))
    return out
B=al(R+'suit/basic_standF_suit_panel.webp');fb=M['standF_suit']['foot'];eb=edges(B);cb=crease('standF_suit',B)
def ref(s):
    sg=1 if s==0 else -1;t=cb[s][1];return {min(t)*-1+y:sg*((eb[y,s*2]+sg*(eb[y,s*2+1]-1))-t[y]) for y in t if not np.isnan(eb[y,s*2])}  # 주름선 꼭대기에서 잰 높이 → 폭
def armpit(k,A):
    """A = 폭을 맞춘 패널 → 겨드랑이 주름선까지 올린 패널"""
    o=al(R+f'suit/basic_{k}_panel.webp');S=al(R+f'suit/basic_{k}.webp');H,W=A.shape;N=A.copy();fo=M[k]['foot'];e=edges(A);L=lum(k);x=np.arange(W)
    for s,(y0,t) in enumerate(crease(k,o)):
        if fo-y0<410 or not t or fo-min(t)<460:print(k,s,'팔이 가림, 그대로');continue
        sg=1 if s==0 else -1;rf=ref(s);top=min(t);inn=np.full(H,np.nan);out=np.full(H,np.nan)
        for y in t:
            v=rf.get(y-top)
            if v is not None:inn[y]=t[y]+sg*v;out[y]=t[y]
        lo=fo-362                                   # 여기부터 아래는 이미 맞춘 선
        for y in range(lo,lo+12):inn[y]=e[y,s*2]+sg*(e[y,s*2+1]-1)
        ys=np.where(~np.isnan(inn))[0];a=ys[0];inn[a:lo+1]=np.interp(np.arange(a,lo+1),ys,inn[ys]);inn=smooth(inn,27)
        for y in range(a,a+22):                     # 꼭대기는 뾰족하게
            if not np.isnan(out[y]):inn[y]=out[y]+(inn[y]-out[y])*((y-a)/22)**.8
        for y in range(a,lo):
            q=out[y] if not np.isnan(out[y]) else e[y,s*2]
            if s==0:c=np.clip(inn[y]+1-x,0,1)*(x>=q-1)
            else:c=np.clip(x-inn[y]+1,0,1)*(x<=q+1)
            N[y]=np.maximum(N[y],c*S[y])
        # 주름선 바깥(팔)에 남은 점은 지움
        for y in range(a,min(y0+6,H)):
            if y in t:N[y][(x<t[y]-6) if s==0 else (x>t[y]+6)]=0
        print(k,s,'꼭대기',fo-a)
    return N
def save(k,N):
    a=np.uint8(np.round(N*255));Image.fromarray(np.dstack([np.full_like(a,255)]*3+[a]),'RGBA').save(R+f'suit/basic_{k}_panel.webp','WEBP',lossless=True,quality=100,method=6)
def q8(N):return np.round(N*255)/255
if __name__=='__main__':
    res={}
    for k in ['ok_suit','vee_suit','heart_suit','wave_0_suit','wave_1_suit']:res[k]=armpit(k,q8(widen(k)[1]))
    for i in range(4):
        res[f'walkF_suit_{i}']=armpit(f'walkF_suit_{i}',q8(walk(f'walkF_suit_{i}','standF_suit')[1]))
        res[f'walkB_suit_{i}']=walk(f'walkB_suit_{i}','standB_suit')[1]
    for k,N in res.items():save(k,N)
