# 고른 곡 두 개를 반복용으로: 앞뒤에 곡의 끝·처음을 0.25초씩 이어 붙임 → 어떤 휴대폰이 앞뒤를 조금 잘라도 가운데(정확히 한 바퀴)만 돌려 이음새가 안 남
import wave,sys,subprocess,os
src,out,br=sys.argv[1:4]
w=wave.open(src);p=w.getparams();b=w.readframes(p.nframes);k=int(p.framerate*.25)*p.nchannels*p.sampwidth
t=out+'.wav';o=wave.open(t,'wb');o.setparams(p);o.writeframes(b[-k:]+b+b[:k]);o.close()
subprocess.run(['afconvert','-f','m4af','-d','aac','-b',br,'-q','127','-s','2',t,out],check=True);os.remove(t);print(out,p.nframes,p.framerate,os.path.getsize(out))
