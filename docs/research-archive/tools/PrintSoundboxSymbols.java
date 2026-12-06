import ghidra.app.script.GhidraScript;
import ghidra.program.model.symbol.Symbol;
public class PrintSoundboxSymbols extends GhidraScript {
    @Override public void run() throws Exception {
        println("PROGRAM=" + currentProgram.getName());
        var st = currentProgram.getSymbolTable();
        int n = 0;
        for (Symbol s : st.getAllSymbols(true)) {
            String name = s.getName();
            if (name.contains("AMLibraryManager") &&
                (name.contains("loadPreset") || name.contains("preloadPreset") ||
                 name.contains("setLoadedPreset") || name.contains("loadGroupWithName") ||
                 name.contains("importPackFinished") || name.contains("ImportPackJob"))) {
                println(s.getAddress() + " " + name + " [" + s.getSource() + "]");
                n++;
            }
        }
        println("MATCHES=" + n);
    }
}
