import os,subprocess,time,signal,json,tempfile,shutil
from pathlib import Path
p=Path(__file__).resolve().parent;rt=Path(tempfile.mkdtemp(prefix='re-riffer-pw-'))
home=p.parent/'isolated-home'
base=os.environ.copy();base.update(PIPEWIRE_RUNTIME_DIR=str(rt),PIPEWIRE_REMOTE='pipewire-0')
env=base.copy();env.update(HOME=str(home),XDG_CONFIG_HOME=str(home/'config'),XDG_DATA_HOME=str(home/'data'),XDG_CACHE_HOME=str(home/'cache'))
def wait(proc,fn,t=40):
 end=time.monotonic()+t
 while time.monotonic()<end:
  if fn():return
  if proc.poll() is not None:raise RuntimeError(f'child exited {proc.returncode}')
  time.sleep(.15)
 raise RuntimeError('timeout')
def stop(proc):
 if proc and proc.poll() is None:
  os.killpg(proc.pid,signal.SIGTERM)
  try:proc.wait(timeout=5)
  except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
with (p/'pw.log').open('w') as log:
 server=subprocess.Popen(['pipewire','-c','pipewire.conf'],env=base,stdout=log,stderr=log,start_new_session=True)
 host=None
 try:
  time.sleep(2)
  with (p/'host.log').open('w') as hl:
   host=subprocess.Popen(['xvfb-run','-a','pw-jack','python3','-u',str(p/'host.py'),str(p.parent/'payload/Riffer 4.vst3'),str(p)],env=env,stdout=hl,stderr=hl,start_new_session=True)
   wait(host,lambda:'READY' in (p/'host.log').read_text(errors='replace'))
   for j in range(4):
    wait(host,lambda:(p/f'{j}.prepared').exists())
    sig=None
    try:
     with (p/f'{j}.log').open('w') as sl:
      sig=subprocess.Popen(['pw-jack',str(p/'midi'),str(p/f'{j}.start'),str(p/f'{j}.csv'),'0'],env=base,stdout=sl,stderr=sl,start_new_session=True)
      wait(sig,lambda:'READY' in (p/f'{j}.log').read_text(errors='replace'))
      print('PORTS',subprocess.check_output(['pw-link','-io'],env=base,text=True),flush=True)
      for a,b in [('RE_midi:send','Riffer 4:events-in'),('Riffer 4:events-out','RE_midi:receive')]:subprocess.run(['pw-link',a,b],env=base,check=True)
      (p/f'{j}.start').touch();time.sleep(0.75)
      (p/f'{j}.request').touch();wait(host,lambda:(p/f'{j}.ack').exists())
      assert sig.wait(timeout=18)==0
      print('CASE',j,(p/f'{j}.ack').read_text(),(p/f'{j}.log').read_text(),flush=True)
    finally:stop(sig)
    (p/f'{j}.done').touch()
   print('HOST EXIT',host.wait(timeout=20),flush=True)
 finally:stop(host);stop(server);shutil.rmtree(rt)
