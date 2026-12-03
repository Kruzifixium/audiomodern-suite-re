set pagination off
set confirm off
set disable-randomization on
starti
python
import gdb
BINARY="/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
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
target=base+0x8e7697
print("RUNTIME_BASE=0x%x GENERATOR_EVENT_WRITE=0x%x"%(base,target))

class EventBP(gdb.Breakpoint):
    hits=0
    def __init__(self):
        super().__init__("*0x%x"%target)
    def stop(self):
        EventBP.hits += 1
        print("\nEVENT_HIT=%d"%EventBP.hits)
        for reg in ("rbx","r12","r14","r15","rbp","r9","r10","r8","rcx"):
            try: print("%s=0x%x"%(reg,int(gdb.parse_and_eval("$"+reg))))
            except: pass
        gdb.execute("x/8gx $rbx")
        gdb.execute("x/16wx $rbx")
        try:
            print("EVENT_DOUBLES")
            gdb.execute("p *(double*)($rbx+8)")
            gdb.execute("p *(double*)($rbx+16)")
        except:
            pass
        if EventBP.hits >= 8:
            gdb.execute("detach")
            gdb.execute("quit")
        return False

EventBP()
gdb.execute("continue")
end
