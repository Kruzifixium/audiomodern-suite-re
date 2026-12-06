import gdb

BINARY="/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
GEN=0x8e4ae0
FACT=0x8e5220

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
    if len(cols)>=5 and cols[3] in ("0x0","0000000000000000"):
        base=int(cols[0],16)
        break
if base is None:
    raise RuntimeError("no main mapping")

gen_addr=base+GEN
fact_addr=base+FACT
armed=[False]

class Gen(gdb.Breakpoint):
    def __init__(self):
        super().__init__("*0x%x"%gen_addr)
    def stop(self):
        rdx=int(gdb.parse_and_eval("$rdx"))
        print("GEN_INPUT config=0x%x field58=0x%x field5c=0x%x field60=0x%x fieldb8=0x%x" % (
            rdx,
            int(gdb.parse_and_eval("*((unsigned int*)0x%x)" % (rdx+0x58))),
            int(gdb.parse_and_eval("*((unsigned int*)0x%x)" % (rdx+0x5c))),
            int(gdb.parse_and_eval("*((unsigned int*)0x%x)" % (rdx+0x60))),
            int(gdb.parse_and_eval("*((unsigned int*)0x%x)" % (rdx+0xb8))),
        ))
        armed[0]=True
        return False

class Factory(gdb.Breakpoint):
    def __init__(self):
        super().__init__("*0x%x"%fact_addr)
    def stop(self):
        if not armed[0]:
            return False
        esi=int(gdb.parse_and_eval("$esi"))
        print("FACTORY_HIT esi=%d (0x%x)"%(esi,esi))
        gdb.execute("detach")
        gdb.execute("quit")
        return True

Gen()
Factory()
gdb.execute("continue")
