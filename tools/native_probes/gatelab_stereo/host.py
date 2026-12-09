import os,sys,time,json
from pathlib import Path
sys.path.insert(0,'/usr/share/carla')
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'audiomodern-suite-re'))
import carla_backend as c
from common.vst3_state import decode_host_component,split_vc2
from common.juce_memoryblock import decode_memory_block
import struct,base64,re
from common.juce_memoryblock import encode_memory_block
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
 original=h.get_chunk_data(0)
 for j in range(6):
  req=p/f'{j}.request';end=time.monotonic()+60
  while not req.exists() and time.monotonic()<end:h.engine_idle();time.sleep(.02)
  if not req.exists():raise RuntimeError('request timeout')
  params=json.loads(req.read_text())
  native=decode_host_component(original)
  size=struct.unpack_from('<I',native,4)[0]
  xml=native[8:8+size]
  edits=dict(numSteps=4,sequenceStart=0,sequenceEnd=3,smooth=params['smooth'],dryWet=params['wet'],quantization=7,stereoSequencerActive=params['stereo'],Envelope_Enabled=0,densityEnabled=0,infinityActive=0,motionActive=0,shuffle=0.0,filterActive=0)
  for i,v in enumerate(params['pattern']):edits[f'stepsLeftVolume{i}']=v
  for i,v in enumerate(params['right']):edits[f'stepsRightVolume{64+i}']=v
  for k,v in edits.items():
   xml,count=re.subn(rb'(?<= )'+k.encode()+rb'="[^"]*"',k.encode()+b'="'+str(v).encode()+b'"',xml,count=1)
   assert count==1,k
  n=b'VC2!'+struct.pack('<I',len(xml))+xml+native[8+size:]
  raw=base64.b64decode(original);sz=struct.unpack_from('<I',raw,4)[0]
  outer=raw[8:8+sz]
  outer,count=re.subn(rb'(<IComponent>)[^<]*(</IComponent>)',lambda m:m[1]+encode_memory_block(n).encode()+m[2],outer,count=1);assert count==1
  changed=base64.b64encode(b'VC2!'+struct.pack('<I',len(outer))+outer+raw[8+sz:]).decode()
  h.set_chunk_data(0,changed);settle()
  chunk=h.get_chunk_data(0);(p/f'{j}.chunk').write_text(chunk)
  d,_=split_vc2(decode_host_component(chunk));seq=d.find('sequencer')
  actual={k:float(seq.attrib[k]) for k in edits}
  print('STATE',j,actual,flush=True)
  assert all(abs(actual[k]-float(v))<1e-6 for k,v in edits.items())
  r=dict(request=params,readback=actual,transport=h.get_transport_info())
  (p/f'{j}.ack.tmp').write_text(json.dumps(r));(p/f'{j}.ack.tmp').rename(p/f'{j}.ack')
  print('ACK',j,r,flush=True)
  end=time.monotonic()+40
  while not (p/f'{j}.done').exists() and time.monotonic()<end:h.engine_idle();time.sleep(.02)
  if not (p/f'{j}.done').exists():raise RuntimeError('capture timeout')
finally:
 h.remove_all_plugins();print('CLOSE',h.engine_close(),flush=True)
