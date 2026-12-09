import os,subprocess,time,signal,json
from pathlib import Path
root=Path.cwd(); runtime=root/'suite-audio-filter-grid-20261209';rt=runtime/'pw';rt.mkdir(mode=0o700,exist_ok=True)
base=os.environ.copy();base.update(PIPEWIRE_RUNTIME_DIR=str(rt),PIPEWIRE_REMOTE='pipewire-0')
def wait(p,fn,timeout=45):
 end=time.monotonic()+timeout
 while time.monotonic()<end:
  if fn():return
  if p.poll() is not None:raise RuntimeError(f'child exited {p.returncode}')
  time.sleep(.15)
 raise RuntimeError('timeout')
def stop(p):
 if p and p.poll() is None:
  os.killpg(p.pid,signal.SIGTERM)
  try:p.wait(timeout=5)
  except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
with (runtime/'pw.log').open('w') as log:
 p=subprocess.Popen(['pipewire','-c','pipewire.conf'],env=base,stdout=log,stderr=log,start_new_session=True)
 try:
  time.sleep(2)
  for name,home,prefix,chirp,params in [('Filterstep_64',root/'suite-audit-bridge-home',root/'suite-audit-wineprefix',1,[[[0, 0], [1, 0], [2, 0.5], [9, 1]], [[0, 0], [1, 0.13], [2, 0.5], [9, 1]], [[0, 0], [1, 1], [2, 0.5], [9, 1]], [[0, 0.5], [1, 0], [2, 0.5], [9, 1]], [[0, 0.5], [1, 0.13], [2, 0.5], [9, 1]], [[0, 0.5], [1, 1], [2, 0.5], [9, 1]], [[0, 1], [1, 0], [2, 0.5], [9, 1]], [[0, 1], [1, 0.13], [2, 0.5], [9, 1]], [[0, 1], [1, 1], [2, 0.5], [9, 1]], [[0, 1], [1, 0.5], [2, 0.01], [9, 1]], [[0, 1], [1, 0.5], [2, 0.11], [9, 1]], [[0, 1], [1, 0.5], [2, 0.33], [9, 1]], [[0, 1], [1, 0.5], [2, 0.83], [9, 1]]])]:
   folder=runtime/name;folder.mkdir(exist_ok=False)
   env=base.copy();env.update(HOME=str(home),XDG_CONFIG_HOME=str(home/'config'),XDG_DATA_HOME=str(home/'data'),XDG_CACHE_HOME=str(home/'cache'),WINEPREFIX=str(prefix),WINEDEBUG='-all')
   q=None
   try:
    with (folder/'host.log').open('w') as cl:
     q=subprocess.Popen(['xvfb-run','-a','pw-jack','python3','-u',str(runtime/'host.py'),str(home/'.vst3/yabridge'/f'{name}.vst3'),str(folder)],env=env,stdout=cl,stderr=cl,start_new_session=True)
     wait(q,lambda:'READY' in (folder/'host.log').read_text(errors='replace'))
     print('READY',name,flush=True)
     for j,request in enumerate(params):
      s=None
      try:
       (folder/f'{j}.req.tmp').write_text(json.dumps(request));(folder/f'{j}.req.tmp').rename(folder/f'{j}.request')
       wait(q,lambda:(folder/f'{j}.ack').exists())
       print('ACK',name,j,(folder/f'{j}.ack').read_text(),flush=True)
       with (folder/f'{j}.signal.log').open('w') as sl:
        s=subprocess.Popen(['pw-jack',str(runtime/'signal'),str(folder/f'{j}.start'),str(folder/f'{j}.f32'),str(chirp)],env=base,stdout=sl,stderr=sl,start_new_session=True)
        wait(s,lambda:'READY' in (folder/f'{j}.signal.log').read_text(errors='replace'))
        outputs=subprocess.check_output(['pw-link','-o'],env=base,text=True).splitlines()
        inputs=subprocess.check_output(['pw-link','-i'],env=base,text=True).splitlines()
        pin=[x for x in inputs if ':input_' in x];pout=[x for x in outputs if ':output_' in x]
        assert len(pin)==len(pout)==2,(pin,pout)
        for a,b in [('RE_signal:send_L',pin[0]),('RE_signal:send_R',pin[1]),(pout[0],'RE_signal:return_L'),(pout[1],'RE_signal:return_R')]:subprocess.run(['pw-link',a,b],env=base,check=True)
        time.sleep(1);(folder/f'{j}.start').touch()
        assert s.wait(timeout=15)==0
        print('CAPTURE',name,j,flush=True)
      finally:stop(s)
      (folder/f'{j}.done').touch()
     print('HOST EXIT',q.wait(timeout=20),flush=True)
   finally:stop(q)
 finally:stop(p)
