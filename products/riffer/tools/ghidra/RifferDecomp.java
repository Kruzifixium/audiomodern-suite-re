// Targeted decompilation report for Riffer generator
//@category Riffer

import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.program.model.listing.Function;
import ghidra.util.task.ConsoleTaskMonitor;

public class RifferDecomp extends GhidraScript {
    @Override public void run() throws Exception {
        long[] addrs = {
            0x18e4ae0L, 0x18e4f00L, 0x18e5220L, 0x18e57e0L,
            0x18e6250L, 0x18e7290L
        };
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        for (long a : addrs) {
            Function f = currentProgram.getFunctionManager().getFunctionContaining(toAddr(a));
            println("=== TARGET 0x" + Long.toHexString(a) + " ===");
            if (f == null) {
                println("NO FUNCTION");
                continue;
            }
            println("ENTRY " + f.getEntryPoint() + " NAME " + f.getName());
            println("BODY " + f.getBody());
            DecompileResults dr = di.decompileFunction(f, 60, new ConsoleTaskMonitor());
            if (dr != null && dr.getDecompiledFunction() != null) {
                println(dr.getDecompiledFunction().getC());
            } else {
                println("<DECOMP FAILED> " + (dr == null ? "null" : dr.getErrorMessage()));
            }
        }
        di.dispose();
    }
}
