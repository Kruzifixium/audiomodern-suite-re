// Ghidra direct-XRef report for Riffer 4.1.0
//@category Riffer

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import ghidra.program.model.address.*;
import ghidra.util.task.TaskMonitor;
import java.nio.charset.StandardCharsets;

public class RifferXrefReport extends GhidraScript {
    private void show(String needle) throws Exception {
        byte[] p = needle.getBytes(StandardCharsets.UTF_8);
        Address a = currentProgram.getMemory().findBytes(currentProgram.getMinAddress(), p, null, true, TaskMonitor.DUMMY);
        println("=== STRING " + needle + " ===");
        if (a == null) { println("NOT_FOUND"); return; }
        println("ADDR " + a);
        ReferenceManager rm = currentProgram.getReferenceManager();
        for (Reference r : rm.getReferencesTo(a)) {
            Address from = r.getFromAddress();
            Function f = currentProgram.getFunctionManager().getFunctionContaining(from);
            println("REF " + from + " " + r.getReferenceType() + " func=" +
                (f == null ? "<none>" : f.getEntryPoint() + " " + f.getName()));
            byte[] around = new byte[32];
            try {
                currentProgram.getMemory().getBytes(from.subtract(16), around);
                StringBuilder h = new StringBuilder();
                for (byte b : around) h.append(String.format("%02x", b & 0xff));
                println("  BYTES " + h);
            } catch (Exception e) {
                println("  BYTES <unavailable>");
            }
        }
        // References to the immediate container address often reveal RTTI/typeinfo/vtable chains.
        for (Reference r : rm.getReferencesTo(a)) {
            Address from = r.getFromAddress();
            for (Reference rr : rm.getReferencesTo(from)) {
                Function f = currentProgram.getFunctionManager().getFunctionContaining(rr.getFromAddress());
                println("  BACKREF " + rr.getFromAddress() + " " + rr.getReferenceType() + " func=" +
                    (f == null ? "<none>" : f.getEntryPoint() + " " + f.getName()));
            }
        }
    }

    private void funcsNear(long start, long end) {
        println("=== FUNCTIONS " + String.format("%x", start) + ".." + String.format("%x", end) + " ===");
        Address a = toAddr(start);
        Address b = toAddr(end);
        for (Function f : currentProgram.getFunctionManager().getFunctions(a, true)) {
            if (f.getEntryPoint().compareTo(b) > 0) break;
            println("FUNC " + f.getEntryPoint() + " " + f.getName() + " " + f.getParentNamespace().getName(true));
        }
    }

    @Override public void run() throws Exception {
        println("RifferXrefReport " + currentProgram.getExecutablePath());
        println("IMAGE_BASE " + currentProgram.getImageBase());
        show("N14MidiRiffEngine14IRiffAlgorithmE");
        show("N14MidiRiffEngine22StepSequencerAlgorithmE");
        show("Random seed: 0x");
        show("Enable the Smart Randomization algorithm.");
        show("Fill empty 16th-note steps with root ghost notes after the selected algorithm generates a riff.");
        show("Randomize the Pitch, Duration, Velocity, Density and Bend for the selected or linked riff.");
        show("Lock the pitch range. When unlocked, each algorithm chooses its own range per riff generation.");
        show("BassHooks");
        show("HookH");
        show("DeepPulse");
        funcsNear(0x00100000, 0x00300000);
    }
}
