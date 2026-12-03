import gdb

BINARY="/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
GEN=0x8e4ae0
FACT=0x8e5220
STEP=0x8e57e0
seq=[0]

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

class Gen(gdb.Breakpoint):
    def __init__(self): super().__init__("*0x%x"%(base+GEN))
    def stop(self):
        seq[0]+=1
        rdx=int(gdb.parse_and_eval("$rdx"))
        vals=[]
        for off in (0x58,0x5c,0x60,0x64,0x68,0x70,0x78,0xb8,0xbc,0xc0):
            vals.append("%x:%x"%(off,int(gdb.parse_and_eval("*((unsigned int*)0x%x)"%(rdx+off)))))
        print("GEN_CAPTURE #%d config=0x%x %s"%(seq[0],rdx," ".join(vals)))
        return False

class Factory(gdb.Breakpoint):
    def __init__(self): super().__init__("*0x%x"%(base+FACT))
    def stop(self):
        print("FACTORY_CAPTURE esi=%d rdi=0x%x"%(int(gdb.parse_and_eval("$esi")),int(gdb.parse_and_eval("$rdi"))))
        return False

Gen(); Factory()
gdb.execute("continue")
