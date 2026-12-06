import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.util.task.ConsoleTaskMonitor;

public class DecompileSoundboxTargets extends GhidraScript {
    @Override public void run() throws Exception {
        String[] hex = {
            "0x87c840","0x88ec00","0x88ed80","0x88f080",
            "0x89b700","0x89bb40","0x8e3bf0"
        };
        DecompInterface ifc = new DecompInterface();
        ifc.openProgram(currentProgram);
        ConsoleTaskMonitor mon = new ConsoleTaskMonitor();
        for (String h : hex) {
            Address a = toAddr(h);
            Function f = getFunctionContaining(a);
            println("=== TARGET " + h + " ===");
            if (f == null) {
                println("NO FUNCTION");
                continue;
            }
            println("FUNCTION " + f.getEntryPoint() + " " + f.getName());
            DecompileResults r = ifc.decompileFunction(f, 90, mon);
            if (r != null && r.decompiledFunction() != null) {
                println(r.decompiledFunction().getC());
            } else {
                println("DECOMPILER: " + (r == null ? "null" : r.getErrorMessage()));
            }
        }
        ifc.dispose();
    }
}
