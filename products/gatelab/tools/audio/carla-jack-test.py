import os,sys,time
sys.path.insert(0,'/usr/share/carla')
import carla_backend as c
h=c.CarlaHostDLL('/usr/lib/carla/libcarla_standalone2.so',False)
h.set_engine_option(c.ENGINE_OPTION_PROCESS_MODE,c.ENGINE_PROCESS_MODE_MULTIPLE_CLIENTS,'')
h.set_engine_option(c.ENGINE_OPTION_TRANSPORT_MODE,c.ENGINE_TRANSPORT_MODE_INTERNAL,'')
h.set_engine_option(c.ENGINE_OPTION_AUDIO_SAMPLE_RATE,48000,'')
h.set_engine_option(c.ENGINE_OPTION_AUDIO_BUFFER_SIZE,512,'')
if not h.engine_init('JACK','RE-audio'):
 print('INITFAIL',h.get_last_error(),flush=True);sys.exit(2)
try:
 if not h.add_plugin(c.BINARY_NATIVE,c.PLUGIN_VST3,sys.argv[1],None,None,0,None,0):
  print('ADDFAIL',h.get_last_error(),flush=True);sys.exit(3)
 h.set_active(0,True)
 h.transport_bpm(120)
 h.set_parameter_value(0,0,float(sys.argv[2]))
 h.transport_play()
 print('READY',h.get_plugin_info(0),flush=True)
 for i in range(1500):
  h.engine_idle();time.sleep(.03)
finally:
 h.remove_all_plugins()
 print('CLOSE',h.engine_close(),flush=True)
