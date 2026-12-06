import gdb

BINARY="/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
MAPPER=0x8A7B20
hits=[0]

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

class Mapper(gdb.Breakpoint):
    def __init__(self):
        super().__init__("*0x%x"%(base+MAPPER))
    def stop(self):
        hits[0]+=1
        print("STYLE_OBJECT #%d rdi=0x%x"%(hits[0],int(gdb.parse_and_eval("$rdi"))))
        gdb.execute("x/8gx $rdi")
        try:
            gdb.execute("x/s *(char**)$rdi")
        except Exception as e:
            print("PTR0_STR_ERROR %s"%e)
        try:
            p0=int(gdb.parse_and_eval("*(unsigned long*)$rdi"))
            print("PTR0=0x%x"%p0)
            gdb.execute("x/8gx 0x%x"%p0)
            try:
                gdb.execute("x/s *(char**)0x%x"%p0)
            except Exception:
                pass
        except Exception as e:
            print("PTR0_READ_ERROR %s"%e)
        if hits[0] >= 12:
            gdb.execute("detach")
            gdb.execute("quit")
        return False

Mapper()
gdb.execute("continue")
