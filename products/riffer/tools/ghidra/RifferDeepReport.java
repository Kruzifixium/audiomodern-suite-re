// Ghidra headless Java post-script for Riffer 4.1.0 deep RE
//@category Riffer

import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import ghidra.program.model.data.*;
import ghidra.util.task.ConsoleTaskMonitor;

import java.util.*;

public class RifferDeepReport extends GhidraScript {
    private static final String[] NEEDLES = {
        "MidiRiffEngine", "StepSequencerAlgorithm", "IRiffAlgorithm",
        "AMManager", "AMSequencer", "AMRiff", "Density", "Duration",
        "Velocity", "Bend", "Infinity", "Random", "Remix", "Scale"
    };

    private boolean hit(String s) {
        if (s == null) return false;
        String t = s.toLowerCase();
        for (String n : NEEDLES) if (t.contains(n.toLowerCase())) return true;
        return false;
    }

    private void reportFunctions() {
        FunctionManager fm = currentProgram.getFunctionManager();
        SymbolTable sm = currentProgram.getSymbolTable();
        println("=== FUNCTION COUNT ===");
        println(Long.toString(fm.getFunctionCount()));
        println("=== MATCHED FUNCTIONS ===");
        int count = 0;
        for (Function f : fm.getFunctions(true)) {
            String name = f.getName();
            Namespace ns = f.getParentNamespace();
            String nsName = ns == null ? "" : ns.getName(true);
            if (hit(name) || hit(nsName)) {
                println("FUNC " + f.getEntryPoint() + " " + nsName + "::" + name);
                count++;
            }
        }
        println("MATCHED_FUNCTIONS " + count);
        println("=== MATCHED SYMBOLS ===");
        for (Symbol s : sm.getAllSymbols(true)) {
            String name = s.getName();
            if (hit(name)) {
                println("SYM " + s.getAddress() + " " + s.getSymbolType() + " " + name);
            }
        }
    }

    private void reportStringRefs() {
        String[] strings = {
            "Random seed: 0x",
            "Enable the Smart Randomization algorithm.",
            "Fill empty 16th-note steps with root ghost notes after the selected algorithm generates a riff.",
            "Lock the pitch range. When unlocked, each algorithm chooses its own range per riff generation.",
            "Randomize the Pitch, Duration, Velocity, Density and Bend for the selected or linked riff."
        };
        println("=== STRING REFERENCES ===");
        Listing listing = currentProgram.getListing();
        ReferenceManager rm = currentProgram.getReferenceManager();
        for (Data d : listing.getDefinedData(true)) {
            Object value = d.getValue();
            if (!(value instanceof String)) continue;
            String valueStr = (String)value;
            for (String needle : strings) {
                if (!valueStr.contains(needle)) continue;
                println("STRING " + d.getAddress() + " " + needle);
                for (Reference r : rm.getReferencesTo(d.getAddress())) {
                    Function f = currentProgram.getFunctionManager().getFunctionContaining(r.getFromAddress());
                    println("  REF " + r.getFromAddress() + " -> " +
                        (f == null ? "<no-func>" : f.getEntryPoint() + " " + f.getName()));
                }
            }
        }
    }

    private void decompileMatches() {
        println("=== DECOMPILATION ===");
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        int emitted = 0;
        for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
            String name = f.getName();
            Namespace ns = f.getParentNamespace();
            String nsName = ns == null ? "" : ns.getName(true);
            if (!((name + " " + nsName).contains("MidiRiffEngine") ||
                  name.contains("StepSequencerAlgorithm") ||
                  name.contains("IRiffAlgorithm"))) continue;
            println("DECOMP " + f.getEntryPoint() + " " + nsName + "::" + name);
            DecompileResults dr = di.decompileFunction(f, 45, new ConsoleTaskMonitor());
            if (dr != null && dr.getDecompiledFunction() != null) {
                println(dr.getDecompiledFunction().getC());
            } else {
                println("<decompile unavailable>");
            }
            emitted++;
            if (emitted >= 40) break;
        }
        di.dispose();
        println("DECOMPILED " + emitted);
    }

    @Override
    public void run() throws Exception {
        println("RifferDeepReport: " + currentProgram.getExecutablePath());
        println("IMAGE_BASE " + currentProgram.getImageBase());
        println("LANGUAGE " + currentProgram.getLanguageID());
        reportFunctions();
        reportStringRefs();
        decompileMatches();
    }
}
