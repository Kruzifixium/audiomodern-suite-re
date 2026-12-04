import gdb,json,os,struct
BINARY='/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4'
OUT=os.environ.get('RIFFER_BANK_OUT','evidence/bass_profile_bank.json')
gdb.execute('set pagination off'); gdb.execute('set confirm off'); gdb.execute('set disable-randomization on'); gdb.execute('starti')
base=None
for line in gdb.execute('info proc mappings',to_string=True).splitlines():
 c=line.split()
 if BINARY in line and len(c)>=5 and c[3] in ('0x0','0000000000000000'):
  base=int(c[0],16); break
assert base is not None
inf=gdb.selected_inferior()
def rd(a,n): return bytes(inf.read_memory(a,n))
def u32(a): return struct.unpack('<I',rd(a,4))[0]
def u64(a): return struct.unpack('<Q',rd(a,8))[0]
def cstr(a):
 return rd(a,96).split(b'\0',1)[0].decode('ascii','replace') if a else None
class BP(gdb.Breakpoint):
 def __init__(self): super().__init__('*0x%x'%(base+0x9847cf))
 def stop(self):
  b=u64(base+0x202eea0); e=u64(base+0x202eea8); cap=u64(base+0x202eeb0)
  n=(e-b)//0x20 if b and e>=b and e-b<0x10000 else 0
  rows=[]
  for i in range(n):
   a=b+i*0x20
   rows.append({'i':i,'addr':hex(a),'id':u32(a),'u32_4':u32(a+4),'u64_8':hex(u64(a+8)),
                'p10':hex(u64(a+0x10)),'p18':hex(u64(a+0x18)),
                's10':cstr(u64(a+0x10)),'s18':cstr(u64(a+0x18)),'raw':rd(a,0x20).hex()})
  json.dump({'begin':hex(b),'end':hex(e),'cap':hex(cap),'count':n,'rows':rows},open(OUT,'w'),indent=2)
  print('BANK',hex(b),hex(e),'count',n)
  for x in rows: print(x['i'],x['id'],repr(x['s10']),repr(x['s18']))
  gdb.execute('detach'); gdb.execute('quit'); return True
BP(); gdb.execute('continue')
