import gdb

BINARY="/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
GEN=0x8e4ae0
FUNC=0x8a7b20
STRINGS={
    "Pulse":0xa6f8ce,
    "Hook":0xa3190e,
    "Guitar":0xa585ed,
    "Lead Arps":0xa31948,
    "Neon Drive":0xa3197c,
    "Rubycon Loop":0xa31997,
    "Bass Hooks":0xa31961,
    "BassHooks":0xa5e72c,
    "Bass":0xa292be,
}

gdb.execute("set pagination off")
gdb.execute("set confirm off")
gdb.execute("set disable-randomization on")
gdb.execute("starti")

maps=gdb.execute("info proc mappings",to_string=True)
base=None
for line in maps.splitlines():
    if BINARY not in line: continue
    cols=line.split()
    if len(cols)>=5 and cols[3] in ("0x0","0000000000000000"):
        base=int(cols[0],16); break
if base is None: raise RuntimeError("no main mapping")

class Probe(gdb.Breakpoint):
    def __init__(self): super().__init__("*0x%x"%(base+GEN))
    def stop(self):
        print("STYLE_MAPPER_RUNTIME")
        for name,off in STRINGS.items():
            try:
                out=gdb.execute("p ((int (*)(const char *))0x%x)(0x%x)"%(base+FUNC,base+off),to_string=True)
                print("%s => %s"%(name,out.strip()))
            except Exception as e:
                print("%s => ERROR %s"%(name,e))
        gdb.execute("detach")
        gdb.execute("quit")
        return True

Probe()
gdb.execute("continue")
