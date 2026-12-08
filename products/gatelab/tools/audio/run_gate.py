import os,subprocess,time,signal,sys
from pathlib import Path
root=Path.cwd(); runtime=root/'suite-audio-runtime';rt=runtime/'pw';home=root/'products/gatelab/runtime-audit-bridge-home'
base=os.environ.copy();base.update(PIPEWIRE_RUNTIME_DIR=str(rt),PIPEWIRE_REMOTE='pipewire-0')
env=base.copy();env.update(HOME=str(home),XDG_CONFIG_HOME=str(home/'config'),XDG_DATA_HOME=str(home/'data'),XDG_CACHE_HOME=str(home/'cache'),WINEPREFIX=str(root/'products/gatelab/runtime-audit-wineprefix'),WINEDEBUG='-all')
def wait_ready(p,log):
 for _ in range(90):
  txt=log.read_text(errors='replace')
  if 'READY' in txt:return
  if p.poll() is not None:raise RuntimeError(txt[-3000:])
  time.sleep(.5)
 raise RuntimeError('timeout waiting for '+str(log))
def stop(p):
 if p and p.poll() is None:
  os.killpg(p.pid,signal.SIGTERM)
  try:p.wait(timeout=5)
  except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
with open(runtime/'gate-pw.log','w') as log:
 p=subprocess.Popen(['pipewire','-c','pipewire.conf'],env=base,stdout=log,stderr=log,start_new_session=True)
 try:
  time.sleep(2)
  for wet in (0,1):
   q=sig=None
   start=runtime/f'gate-{wet}.start';start.unlink(missing_ok=True)
   try:
    with open(runtime/f'gate-{wet}-host.log','w') as cl,open(runtime/f'gate-{wet}-signal.log','w') as sl:
     q=subprocess.Popen(['xvfb-run','-a','pw-jack','python3','-u',str(runtime/'carla-jack-test.py'),str(home/'.vst3/yabridge/Gatelab 2.vst3'),str(wet)],env=env,stdout=cl,stderr=cl,start_new_session=True)
     wait_ready(q,runtime/f'gate-{wet}-host.log')
     sig=subprocess.Popen(['pw-jack',str(runtime/'jack_signal'),str(start),str(runtime/f'gate-{wet}.f32')],env=base,stdout=sl,stderr=sl,start_new_session=True)
     wait_ready(sig,runtime/f'gate-{wet}-signal.log')
     ports=subprocess.check_output(['pw-link','-io'],env=base,text=True)
     print('PORTS',ports,flush=True)
     lines=ports.splitlines()
     plugs=[x.strip() for x in lines if x.startswith('Gatelab 2:')]
     print('PLUGS',plugs,flush=True)
     # discover port types explicitly
     outputs=subprocess.check_output(['pw-link','-o'],env=base,text=True).splitlines()
     inputs=subprocess.check_output(['pw-link','-i'],env=base,text=True).splitlines()
     print('INPUTS',inputs,'OUTPUTS',outputs,flush=True)
     pin=[x for x in inputs if x.startswith('Gatelab 2:input_')]
     pout=[x for x in outputs if x.startswith('Gatelab 2:output_')]
     if len(pin)!=2 or len(pout)!=2:raise RuntimeError('ambiguous audio ports')
     for a,b in [('RE_signal:send_L',pin[0]),('RE_signal:send_R',pin[1]),(pout[0],'RE_signal:return_L'),(pout[1],'RE_signal:return_R')]:
      subprocess.run(['pw-link',a,b],env=base,check=True)
     time.sleep(1);start.touch()
     print('WET',wet,'SIGNAL EXIT',sig.wait(timeout=20),flush=True)
   finally:stop(sig);stop(q)
 finally:stop(p)
