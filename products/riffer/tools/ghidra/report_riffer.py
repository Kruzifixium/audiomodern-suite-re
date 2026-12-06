# Ghidra headless post script
from ghidra.program.model.symbol import SymbolType

fm = currentProgram.getFunctionManager()
sm = currentProgram.getSymbolTable()
mem = currentProgram.getMemory()

needles = [
    "MidiRiffEngine",
    "StepSequencerAlgorithm",
    "IRiffAlgorithm",
    "randomizationEngine",
    "AMRiffController",
    "AMSequencer",
    "Scale",
    "Density",
    "Duration",
    "Velocity",
    "Bend",
    "Infinity",
    "Genre",
    "Preset",
]

out = []
for f in fm.getFunctions(True):
    n = f.getName()
    q = f.getParentNamespace()
    ns = q.getName(True) if q else ""
    hay = (n + " " + ns).lower()
    if any(x.lower() in hay for x in needles):
        out.append((str(f.getEntryPoint()), n, ns))

out.sort()
for a,n,ns in out:
    print("FUNC", a, ns, "::", n)

print("FUNCTION_COUNT", fm.getFunctionCount())

print("SYMBOL_MATCHES")
for s in sm.getAllSymbols(True):
    n = s.getName()
    if any(x.lower() in n.lower() for x in needles):
        print("SYM", s.getAddress(), s.getSymbolType(), n)
