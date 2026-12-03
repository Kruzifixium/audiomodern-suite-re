import gdb

BINARY="/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
GEN=0x8E4AE0
MAX_HITS=24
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

class Capture(gdb.Breakpoint):
    def __init__(self):
        super().__init__("*0x%x"%(base+GEN))
        self.silent=True
    def stop(self):
        hits[0]+=1
        rdx=int(gdb.parse_and_eval("$rdx"))
        words=[]
        for i in range(32):
            words.append(int(gdb.parse_and_eval("*((unsigned long*)0x%x)"%(rdx+i*8))))
        print("GEN_MATRIX_HIT #%d rdx=0x%x +58=%x +5c=%x +60=%x +64=%x +68=%x +70=%x +78=%x"%(
            hits[0],rdx,words[11]&0xffffffff,(words[11]>>32)&0xffffffff,
            words[12]&0xffffffff,(words[12]>>32)&0xffffffff,
            words[13]&0xffffffff,(words[14]&0xffffffff),(words[15]&0xffffffff)))
        print("GEN_MATRIX_WORDS "+ " ".join("%016x"%w for w in words[:16]))
        if hits[0] >= MAX_HITS:
            gdb.execute("detach")
            gdb.execute("quit")
            return True
        return False

Capture()
gdb.execute("continue")
