//@category Riffer
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.address.Address;

public class RifferMap extends GhidraScript {
 public void run() throws Exception {
   println("BASE "+currentProgram.getImageBase());
   println("MIN "+currentProgram.getMinAddress()+" MAX "+currentProgram.getMaxAddress());
   println("=== BLOCKS ===");
   for (MemoryBlock b: currentProgram.getMemory().getBlocks())
     println(b.getName()+" "+b.getStart()+".."+b.getEnd()+" "+b.isExecute()+" "+b.isInitialized());
   long[] xs={0x8e4ae0L,0x18e4ae0L,0x1aae4ae0L,0x1fe4ae0L};
   for(long x:xs){
     Address a=toAddr(x);
     println("=== QUERY "+Long.toHexString(x)+" ===");
     Function f=currentProgram.getFunctionManager().getFunctionContaining(a);
     println("CONTAINING "+(f==null?"<none>":f.getEntryPoint()+" "+f.getName()));
     Function at=currentProgram.getFunctionManager().getFunctionAt(a);
     println("AT "+(at==null?"<none>":at.getEntryPoint()+" "+at.getName()));
   }
 }
}