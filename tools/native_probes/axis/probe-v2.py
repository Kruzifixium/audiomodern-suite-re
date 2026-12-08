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
 cases=([(0,.25),(0,.75),(1,.25),(2,.25),(8,.25),(9,.25),(10,.25),(16,.25),(17,3/11),(18,3/11),(24,3/11),(25,.25),(33,.25),(41,1),(49,1),(75,1),(83,.25)] if name=='Playbeat 4' else [(0,.25),(0,.75),(1,.25),(2,.75),(3,.75),(4,.2),(4,.6),(5,0),(5,1/7),(5,2/7),(5,3/7),(5,4/7),(5,5/7),(5,6/7),(5,1),(6,.75),(7,.5),(8,0),(9,0),(10,1),(11,1),(13,.5),(14,.5),(15,1),(16,1)])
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
