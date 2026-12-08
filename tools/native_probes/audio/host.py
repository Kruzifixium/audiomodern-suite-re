import os,sys,time,json
from pathlib import Path
sys.path.insert(0,'/usr/share/carla')
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'audiomodern-suite-re'))
import carla_backend as c
from common.vst3_state import decode_host_component,split_vc2
from common.juce_memoryblock import decode_memory_block
import struct
h=c.CarlaHostDLL('/usr/lib/carla/libcarla_standalone2.so',False)
h.set_engine_option(c.ENGINE_OPTION_PROCESS_MODE,c.ENGINE_PROCESS_MODE_MULTIPLE_CLIENTS,'')
h.set_engine_option(c.ENGINE_OPTION_TRANSPORT_MODE,c.ENGINE_TRANSPORT_MODE_INTERNAL,'')
h.set_engine_option(c.ENGINE_OPTION_AUDIO_SAMPLE_RATE,48000,'')
h.set_engine_option(c.ENGINE_OPTION_AUDIO_BUFFER_SIZE,512,'')
if not h.engine_init('JACK','RE-audio'):raise RuntimeError(h.get_last_error())
p=Path(sys.argv[2]);p.mkdir(exist_ok=True)
def settle():
 for _ in range(25):h.engine_idle();time.sleep(.02)
try:
 if not h.add_plugin(c.BINARY_NATIVE,c.PLUGIN_VST3,sys.argv[1],None,None,0,None,0):raise RuntimeError(h.get_last_error())
 h.set_active(0,True);settle()
 h.transport_bpm(120);h.transport_play();settle()
 print('READY',h.get_plugin_info(0),flush=True)
 for j in range(3):
  req=p/f'{j}.request';end=time.monotonic()+60
  while not req.exists() and time.monotonic()<end:h.engine_idle();time.sleep(.02)
  if not req.exists():raise RuntimeError('request timeout')
  params=json.loads(req.read_text())
  for i,v in params:h.set_parameter_value(0,i,v)
  settle()
  values=[[i,h.get_current_parameter_value(0,i),h.get_parameter_text(0,i)] for i,v in params]
  chunk=h.get_chunk_data(0); (p/f'{j}.chunk').write_text(chunk)
  d,_=split_vc2(decode_host_component(chunk)); seq=d.find('sequencer')
  native=(float(seq.attrib['dryWet']) if 'dryWet' in seq.attrib else struct.unpack_from('<d',decode_memory_block(seq.attrib['state']),0)[0])
  r=dict(request=params,readback=values,native_wet=native,transport=h.get_transport_info())
  (p/f'{j}.ack.tmp').write_text(json.dumps(r));(p/f'{j}.ack.tmp').rename(p/f'{j}.ack')
  print('ACK',j,r,flush=True)
  end=time.monotonic()+40
  while not (p/f'{j}.done').exists() and time.monotonic()<end:h.engine_idle();time.sleep(.02)
  if not (p/f'{j}.done').exists():raise RuntimeError('capture timeout')
finally:
 h.remove_all_plugins();print('CLOSE',h.engine_close(),flush=True)
