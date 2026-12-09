import os,sys,time,json,hashlib
from pathlib import Path
sys.path.insert(0,'/usr/share/carla')
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'audiomodern-suite-re'))
import carla_backend as c
from common.vst3_state import decode_host_component,split_vc2
p=Path(__file__).resolve().parent
name=sys.argv[1]
out=p/name;out.mkdir(exist_ok=False)
h=c.CarlaHostDLL('/usr/lib/carla/libcarla_standalone2.so',False)
for opt,val in [(c.ENGINE_OPTION_PROCESS_MODE,c.ENGINE_PROCESS_MODE_CONTINUOUS_RACK),(c.ENGINE_OPTION_TRANSPORT_MODE,c.ENGINE_TRANSPORT_MODE_INTERNAL),(c.ENGINE_OPTION_AUDIO_SAMPLE_RATE,48000),(c.ENGINE_OPTION_AUDIO_BUFFER_SIZE,512)]:h.set_engine_option(opt,val,'')
if not h.engine_init('SDL','RE-free-axis'):raise RuntimeError(h.get_last_error())
def settle():
 for _ in range(10):h.engine_idle();time.sleep(.03)
def snap(key):
 raw=h.get_chunk_data(0);(out/(key+'.chunk')).write_text(raw)
 native=decode_host_component(raw);root,trailer=split_vc2(native)
 return native,{e.get('id'):float(e.get('value')) for e in root.findall('PARAM')},dict(root.attrib)
try:
 assert h.add_plugin(c.BINARY_NATIVE,c.PLUGIN_VST3,str(p.parent/'.vst3/yabridge'/f'{name}.vst3'),None,None,0,None,0),h.get_last_error()
 h.set_active(0,True);settle()
 assert h.save_plugin_state(0,str(out/'baseline.carxs'))
 base,_,_=snap('baseline')
 cases=([(i,v) for i in range(17) for v in (.25,.75)]+[(9,i/11) for i in range(12)]+[(10,i/10) for i in range(11)] if name=='Panflow' else [(i,v) for i in range(12) for v in (.25,.75)]+[(0,i/2) for i in range(3)]+[(4,i/10) for i in range(11)]+[(5,i/31) for i in range(32)])
 rows=[]
 for j,(idx,v) in enumerate(cases):
  assert h.load_plugin_state(0,str(out/'baseline.carxs'));settle()
  b,bp,ba=snap(f'{j:03d}-before')
  h.set_parameter_value(0,idx,v);settle()
  a,ap,aa=snap(f'{j:03d}-after')
  row=dict(index=idx,input=v,readback=h.get_current_parameter_value(0,idx),text=h.get_parameter_text(0,idx),before_sha=hashlib.sha256(b).hexdigest(),after_sha=hashlib.sha256(a).hexdigest(),baseline_equal=b==base,delta={k:[bp.get(k),ap.get(k)] for k in bp.keys()|ap.keys() if bp.get(k)!=ap.get(k)},attrs={k:[ba.get(k),aa.get(k)] for k in ba.keys()|aa.keys() if ba.get(k)!=aa.get(k)})
  rows.append(row);print(j,json.dumps(row),flush=True)
 (out/'matrix.json').write_text(json.dumps(rows,indent=2)+'\n')
finally:
 h.remove_all_plugins();print('CLOSE',h.engine_close(),flush=True)
