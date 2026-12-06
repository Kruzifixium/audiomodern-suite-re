import gdb
import re

BINARY = "/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
GENERATOR_VA = 0x8E4AE0

gdb.execute("set pagination off")
gdb.execute("set confirm off")
gdb.execute("set disable-randomization on")
gdb.execute("starti")

maps = gdb.execute("info proc mappings", to_string=True)
base = None
for line in maps.splitlines():
    if BINARY not in line:
        continue
    cols = line.split()
    if len(cols) >= 5 and cols[3] in ("0x0", "0000000000000000"):
        base = int(cols[0], 16)
        break

if base is None:
    raise RuntimeError("Could not locate Riffer mapping base")

target = base + GENERATOR_VA
print("RUNTIME_BASE=0x%x" % base)
print("GENERATOR=0x%x" % target)

class GeneratorBreakpoint(gdb.Breakpoint):
    hits = 0
    def __init__(self):
        super().__init__("*0x%x" % target, gdb.BP_BREAKPOINT, internal=False)
    def stop(self):
        GeneratorBreakpoint.hits += 1
        regs = {}
        for r in ("pc","rdi","rsi","rdx","rcx","r8","r9"):
            try:
                regs[r] = int(gdb.parse_and_eval("$" + r))
            except Exception:
                regs[r] = 0
        print("GEN_HIT=%d %s" % (
            GeneratorBreakpoint.hits,
            " ".join("%s=0x%x" % (k,v) for k,v in regs.items())
        ))
        try:
            gdb.execute("x/24gx $rdx")
            gdb.execute("x/24wx $rdx")
        except Exception as exc:
            print("MEMORY_DUMP_ERROR=%s" % exc)
        try:
            gdb.execute("bt 8")
        except Exception:
            pass
        return GeneratorBreakpoint.hits >= 2

GeneratorBreakpoint()
gdb.execute("continue")
print("GENERATOR_HITS=%d" % GeneratorBreakpoint.hits)
gdb.execute("detach")
gdb.execute("quit")
