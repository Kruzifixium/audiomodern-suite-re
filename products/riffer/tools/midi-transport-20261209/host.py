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
 for j,bpm in enumerate((60,90,120,180)):
  h.transport_pause();h.transport_relocate(0);h.transport_bpm(bpm)
  for i in range(25):h.engine_idle();time.sleep(.02)
  (p/f'{j}.prepared').touch()
  wait(p/f'{j}.request')
  h.transport_play()
  started=time.monotonic();start_info=h.get_transport_info()
  while time.monotonic()-started<9.0:
   h.engine_idle();time.sleep(.01)
  before=h.get_transport_info();h.transport_pause()
  for i in range(10):h.engine_idle();time.sleep(.02)
  ack=dict(case=j,bpm=bpm,start=start_info,before_stop=before,after_stop=h.get_transport_info())
  (p/f'{j}.ack').write_text(json.dumps(ack))
  wait(p/f'{j}.done')
finally:
 h.remove_all_plugins();print('CLOSE',h.engine_close(),flush=True)
