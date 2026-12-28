"""Runs a static Linux ARM64 program on this PC in the Unicorn CPU emulator, with just enough of Linux for ours (one thread).

    python tests/arm_emulator.py build/hamster-pi5 tmp check

Needs the PyPI package "unicorn" unpacked in tools/unicorn (pip download unicorn, then unzip the wheel there). About 100 times slower than a Pi.
"""
import sys,struct,time,os
sys.path.insert(0,os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'tools','unicorn'))
from unicorn import *
import unicorn.arm64_const as C
from unicorn.arm64_const import *
X=[getattr(C,'UC_ARM64_REG_X%d'%i) for i in range(31)]
fn=sys.argv[1]; root=sys.argv[2]; args=[a.encode() for a in sys.argv[3:]]; PAGE=16384
uc=Uc(UC_ARCH_ARM64,UC_MODE_ARM); uc.ctl_set_cpu_model(UC_CPU_ARM64_MAX)
b=open(fn,'rb').read(); entry,phoff=struct.unpack_from('<QQ',b,24); phn=struct.unpack_from('<H',b,56)[0]; phva=0; top=0
for i in range(phn):
    t,fl,off,va,pa,fs,ms,al=struct.unpack_from('<IIQQQQQQ',b,phoff+56*i)
    if t==1:
        assert off%PAGE==va%PAGE; lo=va&~(PAGE-1); hi=(va+ms+PAGE-1)&~(PAGE-1); uc.mem_map(lo,hi-lo); uc.mem_write(va,b[off:off+fs]); top=max(top,hi)
        if off<=phoff<off+fs: phva=va+phoff-off
STK=0x7ff0000000; uc.mem_map(STK,0x1000000); sp=STK+0xff0000
def s(x):
    global sp; sp-=len(x)+1; uc.mem_write(sp,x+b'\0'); return sp
av=[s(x) for x in [b'prog']+args]; rnd=s(b'0123456789abcdef'); aux=[3,phva,4,56,5,phn,6,PAGE,9,entry,11,1000,12,1000,13,1000,14,1000,23,0,25,rnd,16,0x1fb,0,0]
v=[len(av)]+av+[0,0]+aux; sp=(sp&~15)-8*len(v); sp&=~15; uc.mem_write(sp,struct.pack('<%dQ'%len(v),*v)); uc.reg_write(UC_ARM64_REG_SP,sp); uc.reg_write(UC_ARM64_REG_CPACR_EL1,uc.reg_read(UC_ARM64_REG_CPACR_EL1)|(3<<20))
brk0=top+0x100000; uc.mem_map(brk0,0x4000000); mm=[0x5000000000]; seen={}; fds={}; nfd=[3]
def cstr(p):
    r=b''
    while True:
        ch=bytes(uc.mem_read(p,1)); p+=1
        if ch==b'\0': return r.decode()
        r+=ch
def P(p): return os.path.join(root,p.lstrip('./').replace('/',os.sep)) if p not in('.','./') else root
def err(e): return (1<<64)-e
def io(n,a,w):
    tot=0; iov=[(a[1],a[2])] if n in(63,64) else [struct.unpack('<QQ',bytes(uc.mem_read(a[1]+16*i,16))) for i in range(a[2])]
    for p,l in iov:
        if not l: continue
        if w:
            d=bytes(uc.mem_read(p,l))
            if a[0] in(1,2): sys.stdout.write(d.decode())
            else: fds[a[0]].write(d)
            tot+=l
        else:
            d=fds[a[0]].read(l); uc.mem_write(p,d); tot+=len(d)
            if len(d)<l: break
    return tot
def intr(uc,no,_):
    n=uc.reg_read(X[8]); a=[uc.reg_read(X[i]) for i in range(6)]; seen[n]=seen.get(n,0)+1; r=0
    try:
        if n in(64,66): r=io(n,a,True)
        elif n in(63,65): r=io(n,a,False)
        elif n==56:
            p=P(cstr(a[1])); fl=a[2]&0xffffffff
            if fl&0o40000: f=None
            elif fl&0o1000: f=open(p,'wb')
            elif fl&3: f=open(p,'r+b')
            else: f=open(p,'rb')
            r=nfd[0]; nfd[0]+=1; fds[r]=f
        elif n==57:
            f=fds.pop(a[0],None); f and f.close()
        elif n==62: r=fds[a[0]].seek(a[1] if a[1]<1<<63 else a[1]-(1<<64),a[2])
        elif n in(82,83): f=fds.get(a[0]); f and (f.flush(),os.fsync(f.fileno()))
        elif n==38: os.replace(P(cstr(a[1])),P(cstr(a[3])))
        elif n==276: os.replace(P(cstr(a[1])),P(cstr(a[3])))
        elif n==37: os.link(P(cstr(a[1])),P(cstr(a[3])))
        elif n==35: os.remove(P(cstr(a[1])))
        elif n in(93,94): print('[exit %d]'%a[0]); uc.emu_stop(); return
        elif n==113: t=time.time(); uc.mem_write(a[1],struct.pack('<qq',int(t),int((t%1)*1e9)))
        elif n==214: r=brk0 if a[0]==0 else a[0]
        elif n==222: r=mm[0]; l=(a[1]+PAGE-1)&~(PAGE-1); uc.mem_map(r,l); mm[0]+=l+PAGE
        elif n in(215,226,96,135,134): r=0
        elif n in(29,25): r=err(25)
        else: print('[unhandled syscall %d]'%n); r=err(38)
    except FileNotFoundError: r=err(2)
    except FileExistsError: r=err(17)
    uc.reg_write(X[0],r)
uc.hook_add(UC_HOOK_INTR,intr)
try: uc.emu_start(entry,0)
except UcError as e: print('UcError',e,hex(uc.reg_read(UC_ARM64_REG_PC)))
print('syscalls used',dict(sorted(seen.items())))
