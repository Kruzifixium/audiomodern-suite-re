import os,sys,time,json,hashlib
from pathlib import Path
sys.path.insert(0,'/usr/share/carla')
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'audiomodern-suite-re'))
import carla_backend as c
from common.vst3_state import decode_host_component,split_vc2
from common.juce_memoryblock import decode_memory_block
p=Path(__file__).resolve().parent
name=sys.argv[1]
out=p/name
out.mkdir(exist_ok=False)
h=c.CarlaHostDLL('/usr/lib/carla/libcarla_standalone2.so',False)
h.set_engine_option(c.ENGINE_OPTION_PROCESS_MODE,c.ENGINE_PROCESS_MODE_CONTINUOUS_RACK,'')
h.set_engine_option(c.ENGINE_OPTION_TRANSPORT_MODE,c.ENGINE_TRANSPORT_MODE_INTERNAL,'')
h.set_engine_option(c.ENGINE_OPTION_AUDIO_SAMPLE_RATE,48000,'')
h.set_engine_option(c.ENGINE_OPTION_AUDIO_BUFFER_SIZE,512,'')
if not h.engine_init('SDL','RE-axis-v2'):raise SystemExit(2)
def settle():
 for _ in range(10):h.engine_idle();time.sleep(.03)
def snap(key):
 text=h.get_chunk_data(0)
 (out/(key+'.chunk')).write_text(text)
 return decode_host_component(text)
def dif(a,b):
 return [i for i,(x,y) in enumerate(zip(a,b)) if x!=y]
try:
 if not h.add_plugin(c.BINARY_NATIVE,c.PLUGIN_VST3,str(p.parent/'.vst3/yabridge'/f'{name}.vst3'),None,None,0,None,0):
  raise RuntimeError(h.get_last_error())
 h.set_active(0,True);settle()
 original=snap('original')
 assert h.save_plugin_state(0,str(out/'original.carxs'))
 assert h.load_plugin_state(0,str(out/'original.carxs'))
 settle()
 base=snap('baseline')
 assert h.save_plugin_state(0,str(out/'baseline.carxs'))
 rows=[]
 cases=([(i,.25 if i<17 or 25<=i<41 or i==83 else (3/11 if 17<=i<25 else 1)) for i in list(range(1,57))+list(range(75,84))] if name=='Playbeat 4' else [(4,i/5) for i in range(6)]+[(6,i/4) for i in range(5)]+[(7,i/4) for i in range(5)]+[(13,i/4) for i in range(5)]+[(14,i/4) for i in range(5)]+[(16,i/2) for i in range(3)])
 for j,(idx,val) in enumerate(cases):
  assert h.load_plugin_state(0,str(out/'baseline.carxs'));settle()
  before=snap(f'{j:02d}-before')
  h.set_parameter_value(0,idx,val);settle()
  rb=h.get_current_parameter_value(0,idx);label=h.get_parameter_text(0,idx)
  after=snap(f'{j:02d}-after')
  row=dict(index=idx,input=val,readback=rb,text=label,before_len=len(before),after_len=len(after),before_sha=hashlib.sha256(before).hexdigest(),after_sha=hashlib.sha256(after).hexdigest(),delta=dif(before,after) if len(before)==len(after) else None)
  if name!='Playbeat 4':
   b,_=split_vc2(before);a,_=split_vc2(after)
   b=b.find('sequencer').attrib;a=a.find('sequencer').attrib
   row['fields']=[k for k in b.keys()|a.keys() if b.get(k)!=a.get(k)]
   for k in ('state','allStepsData'):
    if k in b and k in a:
     x,y=decode_memory_block(b[k]),decode_memory_block(a[k])
     row[k]=dict(before_len=len(x),after_len=len(y),delta=dif(x,y) if len(x)==len(y) else None)
  rows.append(row)
  print(json.dumps({k:v for k,v in row.items() if k not in ('before_sha','after_sha','delta') }|{'delta':row['delta'] if row['delta'] is None or len(row['delta'])<30 else len(row['delta'])}),flush=True)
 (out/'matrix.json').write_text(json.dumps(rows,indent=2)+'\n')
finally:
 h.remove_all_plugins();print('CLOSE',h.engine_close(),flush=True)
