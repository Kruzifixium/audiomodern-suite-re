set pagination off
set confirm off
set verbose off
set disable-randomization on
starti
python
import gdb
pc = int(gdb.parse_and_eval("$pc"))
base = pc - 0x1fca40
target = base + 0x8e4ae0
gdb.execute("set $rbase = %d" % base)
gdb.execute("printf \"RUNTIME_BASE=0x%%lx\\n\", $rbase")
gdb.execute("printf \"GENERATOR=0x%%lx\\n\", 0x%X" % target)
gdb.execute("break *0x%x" % target)
gdb.execute("commands")
gdb.execute("silent")
gdb.execute("printf \"GEN_HIT pc=0x%%lx rdi=0x%%lx rsi=0x%%lx rdx=0x%%lx rcx=0x%%lx r8=0x%%lx r9=0x%%lx\\n\", $pc,$rdi,$rsi,$rdx,$rcx,$r8,$r9")
gdb.execute("x/20gx $rdx")
gdb.execute("bt 8")
gdb.execute("set $hits = $hits + 1")
gdb.execute("if $hits >= 2")
gdb.execute("quit")
gdb.execute("end")
gdb.execute("continue")
end
set $hits = 0
continue
quit
