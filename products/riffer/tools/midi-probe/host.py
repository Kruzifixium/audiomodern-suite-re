import os,sys,time,json
from pathlib import Path
sys.path.insert(0,'/usr/share/carla')
import carla_backend as c
h=c.CarlaHostDLL('/usr/lib/carla/libcarla_standalone2.so',False)
h.set_engine_option(c.ENGINE_OPTION_PROCESS_MODE,c.ENGINE_PROCESS_MODE_MULTIPLE_CLIENTS,'')
h.set_engine_option(c.ENGINE_OPTION_TRANSPORT_MODE,c.ENGINE_TRANSPORT_MODE_INTERNAL,'')
h.set_engine_option(c.ENGINE_OPTION_AUDIO_SAMPLE_RATE,48000,'')
h.set_engine_option(c.ENGINE_OPTION_AUDIO_BUFFER_SIZE,512,'')
if not h.engine_init('JACK','RE-Riffer'):raise RuntimeError(h.get_last_error())
p=Path(sys.argv[2])
def wait(path):
 t=time.monotonic()+60
 while not path.exists() and time.monotonic()<t:h.engine_idle();time.sleep(.02)
 if not path.exists():raise RuntimeError('timeout '+str(path))
try:
 if not h.add_plugin(c.BINARY_NATIVE,c.PLUGIN_VST3,sys.argv[1],None,None,0,None,0):raise RuntimeError(h.get_last_error())
 h.set_active(0,True)
 h.transport_bpm(120)
 for i in range(25):h.engine_idle();time.sleep(.02)
 print('READY',h.get_plugin_info(0),flush=True)
 for j in range(3):
  wait(p/f'{j}.request')
  h.transport_pause();h.transport_relocate(0)
  if j>0:h.transport_play()
  for i in range(10):h.engine_idle();time.sleep(.02)
  ack=dict(case=j,transport=h.get_transport_info(),trigger=j==2,params=[[i,h.get_parameter_info(0,i)['name'],h.get_current_parameter_value(0,i),h.get_parameter_text(0,i)] for i in [4,5,6,69,102]])
  (p/f'{j}.ack').write_text(json.dumps(ack))
  wait(p/f'{j}.done')
  h.transport_pause()
finally:
 h.remove_all_plugins();print('CLOSE',h.engine_close(),flush=True)
