import gdb, os

BINARY="/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
GEN=0x8e4ae0
FACT=0x8e5220
TEST_ID=int(os.environ.get("TEST_ID","1"))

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
        base=int(cols[0],16); break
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
        gdb.execute("set {unsigned int}0x%x = %d"%(rdx+0x58,TEST_ID))
        armed[0]=True
        print("SET_INPUT id=%d config=0x%x +0x58=0x%x"%(TEST_ID,rdx,TEST_ID))
        return False

class Factory(gdb.Breakpoint):
    def __init__(self):
        super().__init__("*0x%x"%fact_addr)
    def stop(self):
        if not armed[0]:
            return False
        esi=int(gdb.parse_and_eval("$esi"))
        rdi=int(gdb.parse_and_eval("$rdi"))
        print("FACTORY_HIT id=%d esi=%d rdi=0x%x"%(TEST_ID,esi,rdi))
        gdb.execute("x/20gx $rdi")
        gdb.execute("x/24wx $rdi")
        gdb.execute("detach")
        gdb.execute("quit")
        return True

Gen()
Factory()
gdb.execute("continue")
