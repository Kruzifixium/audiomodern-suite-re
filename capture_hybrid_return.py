import gdb

BINARY="/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
MAPPER=0x8A7B20
found=[False]

gdb.execute("set pagination off")
gdb.execute("set confirm off")
gdb.execute("set disable-randomization on")
gdb.execute("starti")

maps=gdb.execute("info proc mappings",to_string=True)
base=None
for line in maps.splitlines():
    if BINARY not in line:
        continue
    cols=line.split()
    if len(cols)>=5 and cols[3] in ("0x0","000000000000000000"):
        base=int(cols[0],16)
        break
if base is None:
    for line in maps.splitlines():
        if BINARY in line:
            cols=line.split()
            if len(cols)>=1:
                base=int(cols[0],16); break
if base is None:
    raise RuntimeError("no main mapping")

class HybridReturn(gdb.FinishBreakpoint):
    def __init__(self):
        super().__init__(internal=True)
        self.silent=True
    def stop(self):
        val=int(gdb.parse_and_eval("$eax"))
        print("HYBRID_RETURN eax=%d"%val)
        gdb.execute("detach")
        gdb.execute("quit")
        return True

class Mapper(gdb.Breakpoint):
    def __init__(self):
        super().__init__("*0x%x"%(base+MAPPER))
    def stop(self):
        try:
            p0=int(gdb.parse_and_eval("*(unsigned long*)$rdi"))
            raw=gdb.selected_inferior().read_memory(p0,64).tobytes()
            name=raw.split(b"\0",1)[0].decode("utf-8","replace")
        except Exception as e:
            name="<?>:%s"%e
        if name=="Hybrid":
            print("HYBRID_MAPPER_INPUT")
            HybridReturn()
        return False

Mapper()
gdb.execute("continue")
