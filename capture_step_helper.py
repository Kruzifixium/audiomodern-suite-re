import gdb

BINARY="/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
AFTER_CALL=0x8e581e
GEN_CALLER=0x8e57e0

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

target=base+AFTER_CALL

class BP(gdb.Breakpoint):
    hits=0
    def __init__(self): super().__init__("*0x%x"%target)
    def stop(self):
        BP.hits += 1
        print("STEP_HELPER_RETURN hit=%d base=0x%x pc=0x%x"%(BP.hits,base,int(gdb.parse_and_eval("$pc"))))
        for reg in ("rbp","rsi","rdx","rcx","r8","r9","r10","r12","r14","r15"):
            try: print("%s=0x%x"%(reg,int(gdb.parse_and_eval("$"+reg))))
            except: pass
        print("CALLER_STACK_0x70..0xb0")
        gdb.execute("x/16gx $rsp+0x70")
        print("CONFIG_PTR")
        gdb.execute("p/x *(void**)($rsp+0x40)")
        gdb.execute("x/24wx *(void**)($rsp+0x40)")
        gdb.execute("detach")
        gdb.execute("quit")
        return True

BP()
gdb.execute("continue")
