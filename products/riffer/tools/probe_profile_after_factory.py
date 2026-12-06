import gdb, os

BINARY="/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
GEN=0x8e4ae0
STEP=0x8e57e0
TEST_ID=int(os.environ.get("TEST_ID","1"))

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

gen_addr=base+GEN
step_addr=base+STEP
armed=[False]

class Gen(gdb.Breakpoint):
    def __init__(self): super().__init__("*0x%x"%gen_addr)
    def stop(self):
        rdx=int(gdb.parse_and_eval("$rdx"))
        gdb.execute("set {unsigned int}0x%x = %d"%(rdx+0x58,TEST_ID))
        armed[0]=True
        print("SET_INPUT id=%d config=0x%x"% (TEST_ID,rdx))
        return False

class Step(gdb.Breakpoint):
    def __init__(self): super().__init__("*0x%x"%step_addr)
    def stop(self):
        if not armed[0]: return False
        rdi=int(gdb.parse_and_eval("$rdi"))
        rsi=int(gdb.parse_and_eval("$rsi"))
        rdx=int(gdb.parse_and_eval("$rdx"))
        rcx=int(gdb.parse_and_eval("$rcx"))
        r8=int(gdb.parse_and_eval("$r8"))
        print("STEP_HIT id=%d rdi=0x%x rsi=0x%x rdx=0x%x rcx=%d r8=0x%x"%(TEST_ID,rdi,rsi,rdx,rcx,r8))
        gdb.execute("x/32gx $rdx")
        gdb.execute("x/64wx $rdx")
        gdb.execute("detach")
        gdb.execute("quit")
        return True

Gen(); Step()
gdb.execute("continue")
