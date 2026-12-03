import gdb
gdb.execute("set pagination off")
gdb.execute("set confirm off")
gdb.execute("starti")
print("=== INFO FILES ===")
print(gdb.execute("info files", to_string=True))
print("=== INFO PROC MAPPINGS ===")
try:
    print(gdb.execute("info proc mappings", to_string=True))
except Exception as exc:
    print("MAPPINGS_ERROR=%s" % exc)
print("=== OBJFILES ===")
for obj in gdb.objfiles():
    print("OBJ", obj.filename)
    try:
        for sec in obj.sections():
            print("SEC", sec)
    except Exception as exc:
        print("SECTION_API_ERROR", exc)
gdb.execute("quit")
