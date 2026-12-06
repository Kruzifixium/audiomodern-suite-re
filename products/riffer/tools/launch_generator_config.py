import gdb

BINARY="/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
GEN=0x8E4AE0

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

target=base+GEN

class Capture(gdb.Breakpoint):
    def __init__(self):
        super().__init__("*0x%x"%target)
        self.silent=True
    def stop(self):
        rdx=int(gdb.parse_and_eval("$rdx"))
        print("GEN_CONFIG_CAPTURE rdx=0x%x"%rdx)
        print("REGS rdi=%#x rsi=%#x rdx=%#x rcx=%#x r8=%#x r9=%#x"%(
            int(gdb.parse_and_eval("$rdi")),
            int(gdb.parse_and_eval("$rsi")),
            rdx,
            int(gdb.parse_and_eval("$rcx")),
            int(gdb.parse_and_eval("$r8")),
            int(gdb.parse_and_eval("$r9"))))
        gdb.execute("x/32gx $rdx")
        gdb.execute("x/32wx $rdx")
        print("BACKTRACE")
        gdb.execute("bt 8")
        gdb.execute("detach")
        gdb.execute("quit")
        return True

Capture()
gdb.execute("continue")
