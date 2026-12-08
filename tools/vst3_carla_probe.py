"""Enumerate a legally available VST3 through an isolated Carla/yabridge host.

Run with an isolated HOME, XDG paths and Wine prefix; use SDL_AUDIODRIVER=dummy.
The out directory contains local native state receipts, not publishable assets.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

sys.path.insert(0,"/usr/share/carla")
import carla_backend as c


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plugin",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--set",action="append",default=[],metavar="INDEX:VALUE")
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    host=c.CarlaHostDLL("/usr/lib/carla/libcarla_standalone2.so",False)
    host.set_engine_option(c.ENGINE_OPTION_PROCESS_MODE,c.ENGINE_PROCESS_MODE_CONTINUOUS_RACK,"")
    host.set_engine_option(c.ENGINE_OPTION_TRANSPORT_MODE,c.ENGINE_TRANSPORT_MODE_INTERNAL,"")
    host.set_engine_option(c.ENGINE_OPTION_AUDIO_SAMPLE_RATE,48000,"")
    host.set_engine_option(c.ENGINE_OPTION_AUDIO_BUFFER_SIZE,512,"")
    if not host.engine_init("SDL","RE-Studio-audit"):
        print("INIT_FAIL",host.get_last_error(),flush=True)
        return 2
    def settle():
        for _ in range(10):
            host.engine_idle()
            time.sleep(.03)
    try:
        if not host.add_plugin(c.BINARY_NATIVE,c.PLUGIN_VST3,str(args.plugin.resolve()),None,None,0,None,0):
            print("ADD_FAIL",host.get_last_error(),flush=True)
            return 3
        host.set_active(0,True)
        settle()
        info=host.get_plugin_info(0)
        audio=host.get_audio_port_count_info(0)
        midi=host.get_midi_port_count_info(0)
        rows=[]
        for i in range(host.get_parameter_count(0)):
            rows.append(dict(index=i,info=host.get_parameter_info(0,i),
                data=host.get_parameter_data(0,i),range=host.get_parameter_ranges(0,i),
                current=host.get_current_parameter_value(0,i)))
        (args.out/"parameters.json").write_text(json.dumps(rows,indent=2,default=str)+"\n")
        print("PLUGIN",info["name"],"AUDIO",audio,"MIDI",midi,"PARAMS",len(rows),flush=True)
        def snap(name):
            state=host.get_chunk_data(0) or ""
            (args.out/(name+".chunk")).write_text(state)
            ok=host.save_plugin_state(0,str(args.out/(name+".carxs")))
            return dict(saved=ok,bytes=len(state),sha256=hashlib.sha256(state.encode()).hexdigest())
        base=snap("baseline")
        mutations=[]
        for mutation in args.set:
            i,v=mutation.split(":",1);i=int(i);v=float(v)
            if not 0<=i<len(rows) or not 0<=v<=1:
                raise ValueError("invalid normalized parameter request")
            host.set_parameter_value(0,i,v)
            settle()
            mutations.append(dict(index=i,requested=v,readback=host.get_current_parameter_value(0,i),text=host.get_parameter_text(0,i)))
        changed=snap("changed") if mutations else None
        loaded=host.load_plugin_state(0,str(args.out/"baseline.carxs")) if base["saved"] else False
        settle()
        restored=snap("restored")
        result=dict(plugin=info,audio=audio,midi=midi,parameters=len(rows),
                    baseline=base,changed=changed,restored=restored,loaded=loaded,
                    equal=bool(base["bytes"]) and base["sha256"]==restored["sha256"],
                    mutations=mutations)
        (args.out/"summary.json").write_text(json.dumps(result,indent=2,default=str)+"\n")
        print("SUMMARY",json.dumps(result,default=str),flush=True)
        return 0
    finally:
        host.remove_all_plugins()
        print("ENGINE_CLOSE",host.engine_close(),flush=True)


if __name__=="__main__":
    raise SystemExit(main())
