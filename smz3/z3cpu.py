"""A small 65816: enough to run a routine of A Link to the Past out of its ROM and look at what it left
in memory. The rooms are drawn by the game's own code this way (mapmaker.py)."""
N,V,M,X,D_,I,Z,C=128,64,32,16,8,4,2,1
OPS={}
def _t(s):
    for l in s.strip().split('\n'):
        n,*r=l.split()
        for p in r:
            c,m=p.split(':'); OPS[int(c,16)]=(n,m,n in('LDX','LDY','STX','STY','CPX','CPY'))
_t('''ORA 01:ix 03:s 05:d 07:il 09:# 0D:a 0F:l 11:iy 12:i 13:sy 15:dx 17:ily 19:ay 1D:ax 1F:lx
AND 21:ix 23:s 25:d 27:il 29:# 2D:a 2F:l 31:iy 32:i 33:sy 35:dx 37:ily 39:ay 3D:ax 3F:lx
EOR 41:ix 43:s 45:d 47:il 49:# 4D:a 4F:l 51:iy 52:i 53:sy 55:dx 57:ily 59:ay 5D:ax 5F:lx
ADC 61:ix 63:s 65:d 67:il 69:# 6D:a 6F:l 71:iy 72:i 73:sy 75:dx 77:ily 79:ay 7D:ax 7F:lx
STA 81:ix 83:s 85:d 87:il 8D:a 8F:l 91:iy 92:i 93:sy 95:dx 97:ily 99:ay 9D:ax 9F:lx
LDA A1:ix A3:s A5:d A7:il A9:# AD:a AF:l B1:iy B2:i B3:sy B5:dx B7:ily B9:ay BD:ax BF:lx
CMP C1:ix C3:s C5:d C7:il C9:# CD:a CF:l D1:iy D2:i D3:sy D5:dx D7:ily D9:ay DD:ax DF:lx
SBC E1:ix E3:s E5:d E7:il E9:# ED:a EF:l F1:iy F2:i F3:sy F5:dx F7:ily F9:ay FD:ax FF:lx
ASL 06:d 0A:A 0E:a 16:dx 1E:ax
ROL 26:d 2A:A 2E:a 36:dx 3E:ax
LSR 46:d 4A:A 4E:a 56:dx 5E:ax
ROR 66:d 6A:A 6E:a 76:dx 7E:ax
INC 1A:A E6:d EE:a F6:dx FE:ax
DEC 3A:A C6:d CE:a D6:dx DE:ax
TSB 04:d 0C:a
TRB 14:d 1C:a
STZ 64:d 74:dx 9C:a 9E:ax
BIT 24:d 2C:a 34:dx 3C:ax 89:#
STX 86:d 8E:a 96:dy
STY 84:d 8C:a 94:dx
LDX A2:#x A6:d AE:a B6:dy BE:ay
LDY A0:#x A4:d AC:a B4:dx BC:ax
CPX E0:#x E4:d EC:a
CPY C0:#x C4:d CC:a
BPL 10:r
BMI 30:r
BVC 50:r
BVS 70:r
BCC 90:r
BCS B0:r
BNE D0:r
BEQ F0:r
BRA 80:r
BRL 82:rl''')
IMP=dict(zip([0x08,0x0B,0x18,0x1B,0x28,0x2B,0x38,0x3B,0x48,0x4B,0x58,0x5A,0x5B,0x68,0x78,0x7A,0x7B,0x88,0x8A,0x8B,0x98,0x9A,0x9B,0xA8,0xAA,0xAB,0xB8,0xBA,0xBB,0xC8,0xCA,0xD8,0xDA,0xE8,0xEA,0xEB,0xF8,0xFA],
 'PHP PHD CLC TCS PLP PLD SEC TSC PHA PHK CLI PHY TCD PLA SEI PLY TDC DEY TXA PHB TYA TXS TXY TAY TAX PLB CLV TSX TYX INY DEX CLD PHX INX NOP XBA SED PLX'.split()))
# a branch: which flag it looks at, and what that has to be
WHEN={'BPL':(N,0),'BMI':(N,N),'BVC':(V,0),'BVS':(V,V),'BCC':(C,0),'BCS':(C,C),'BNE':(Z,0),'BEQ':(Z,Z),'BRA':(0,0)}
class Cpu:
    def __init__(s,rom):
        s.rom=rom; s.w=bytearray(0x20000); s.sram=bytearray(0x8000); s.vram=bytearray(0x10000); s.cg=bytearray(512)
        s.a=s.x=s.y=s.d=s.db=0; s.s=0x1FF; s.p=M|X|I; s.vm=0; s.va=0; s.reg={}; s.count=0; s.hooks={}; s.ma=s.prod=s.quo=s.dv=0
    def rd(s,a):
        b=a>>16; o=a&0xFFFF
        if b==0x7E or b==0x7F: return s.w[a&0x1FFFF]
        if o>=0x8000: return s.rom[((b&0x7F)<<15|o&0x7FFF)%len(s.rom)]
        if (b&0x7F)<0x40:
            if o<0x2000: return s.w[o]
            if o==0x4216: return s.prod&255
            if o==0x4217: return s.prod>>8
            if o==0x4214: return s.quo&255
            if o==0x4215: return s.quo>>8
            if o in(0x4210,0x4212): return s.reg.get('t',0) or 0xC2
            return 0
        if (b&0x7F)>=0x70: return s.sram[o&0x7FFF]
        return 0
    def wr(s,a,v):
        b=a>>16; o=a&0xFFFF
        if b==0x7E or b==0x7F: s.w[a&0x1FFFF]=v; return
        if (b&0x7F)<0x40 and o<0x2000: s.w[o]=v; return
        if (b&0x7F)<0x40 and o<0x8000:
            if o==0x2115: s.vm=v
            elif o==0x2116: s.va=s.va&0xFF00|v
            elif o==0x2117: s.va=s.va&0xFF|v<<8
            elif o==0x2118:
                s.vram[s.va*2&0xFFFF]=v
                if not s.vm&0x80: s.va=s.va+1&0xFFFF
            elif o==0x2119:
                s.vram[s.va*2+1&0xFFFF]=v
                if s.vm&0x80: s.va=s.va+1&0xFFFF
            elif o==0x4202: s.ma=v
            elif o==0x4203: s.prod=s.ma*v
            elif o==0x4204: s.dv=s.dv&0xFF00|v
            elif o==0x4205: s.dv=s.dv&0xFF|v<<8
            elif o==0x4206: s.quo,s.prod=(s.dv//v,s.dv%v) if v else (0xFFFF,s.dv)
            elif o==0x420B: s.dma(v)
            else: s.reg[o]=v
            return
        if (b&0x7F)>=0x70 and o<0x8000: s.sram[o]=v
    def dma(s,m):
        for c in range(8):
            if m>>c&1:
                r=lambda k:s.reg.get(0x4300+c*16+k,0)
                mode,dst=r(0),0x2100+r(1); src=r(2)|r(3)<<8; bk=r(4)<<16; n=(r(5)|r(6)<<8) or 0x10000
                pat={0:(0,),1:(0,1),2:(0,0)}.get(mode&7,(0,))
                for i in range(n):
                    s.wr(dst+pat[i%len(pat)],s.rd(bk|src&0xFFFF))
                    if not mode&8: src+=1
    def r16(s,a):
        b=a>>16; o=a&0xFFFF
        if o<0xFFFF:            # (both bytes lie side by side)
            if b==0x7E or b==0x7F: a&=0x1FFFF; w=s.w; return w[a]|w[a+1]<<8
            if o>=0x8000: d=s.rom; a=((b&0x7F)<<15|o&0x7FFF)%len(d); return d[a]|d[a+1]<<8
            if o<0x1FFF and (b&0x7F)<0x40: w=s.w; return w[o]|w[o+1]<<8
        return s.rd(a)|s.rd(a+1)<<8
    def push(s,v): s.w[s.s]=v&255; s.s=s.s-1&0xFFFF
    def pull(s): s.s=s.s+1&0xFFFF; return s.w[s.s]
    def push2(s,v): s.push(v>>8); s.push(v)
    def pull2(s): v=s.pull(); return v|s.pull()<<8
    def nz(s,v,w): s.p=s.p&~(N|Z)|(N if v&(0x8000 if w else 0x80) else 0)|(0 if v else Z)
    def setp(s,v):
        s.p=v
        if v&X: s.x&=255; s.y&=255
    def addr(s,m):
        pc=s.pc; k=s.k; r=s.rd
        if m in('a','ax','ay'):
            v=s.r16(k|pc); s.pc+=2; return (s.db<<16|v)+(s.x if m=='ax' else s.y if m=='ay' else 0)&0xFFFFFF
        if m in('l','lx'):
            v=s.r16(k|pc)|r(k|pc+2)<<16; s.pc+=3; return v+(s.x if m=='lx' else 0)&0xFFFFFF
        v=r(k|pc); s.pc+=1
        if m=='s': return s.s+v&0xFFFF
        if m=='sy': return (s.db<<16|s.r16(s.s+v))+s.y&0xFFFFFF
        z=s.d+v&0xFFFF
        if m=='d': return z
        if m=='dx': return z+s.x&0xFFFF
        if m=='dy': return z+s.y&0xFFFF
        if m=='i': return s.db<<16|s.r16(z)
        if m=='iy': return (s.db<<16|s.r16(z))+s.y&0xFFFFFF
        if m=='ix': return s.db<<16|s.r16(z+s.x&0xFFFF)
        l=s.r16(z)|r(z+2)<<16
        return l+(s.y if m=='ily' else 0)&0xFFFFFF
    def call(s,at,limit=3000000,long=True):
        """run the routine at a 24-bit address until it returns"""
        s0=s.s
        if long: s.push(0xEE); s.push2(0xEEED)
        else: s.push2(0xEEED)
        s.k=at&0xFF0000; s.pc=at&0xFFFF; end=s.s
        n=0; rd=s.rd
        while 1:
            n+=1
            if n>limit: raise RuntimeError('too long at %06x'%(s.k|s.pc))
            if s.pc==0xEEEE: break
            h=s.hooks.get(s.k|s.pc)
            if h and h(s): continue
            op=rd(s.k|s.pc); s.pc+=1
            o=OPS.get(op)
            if o: s.ex(*o); continue
            o=IMP.get(op)
            if o: s.im(o); continue
            pc=s.pc; k=s.k
            if op==0xC2: s.setp(s.p&~rd(k|pc)); s.pc+=1
            elif op==0xE2: s.setp(s.p|rd(k|pc)); s.pc+=1
            elif op==0x20: s.push2(pc+1); s.pc=s.r16(k|pc)
            elif op==0x22: s.push(k>>16); s.push2(pc+2); s.pc=s.r16(k|pc); s.k=rd(k|pc+2)<<16
            elif op==0xFC: s.push2(pc+1); s.pc=s.r16(k|(s.r16(k|pc)+s.x&0xFFFF))
            elif op==0x60: s.pc=s.pull2()+1&0xFFFF
            elif op==0x6B: s.pc=s.pull2()+1&0xFFFF; s.k=s.pull()<<16
            elif op==0x4C: s.pc=s.r16(k|pc)
            elif op==0x5C: s.pc=s.r16(k|pc); s.k=rd(k|pc+2)<<16
            elif op==0x6C: s.pc=s.r16(s.r16(k|pc))
            elif op==0x7C: s.pc=s.r16(k|(s.r16(k|pc)+s.x&0xFFFF))
            elif op==0xDC: v=s.r16(k|pc); s.pc=s.r16(v); s.k=rd(v+2)<<16
            elif op==0xF4: s.push2(s.r16(k|pc)); s.pc+=2
            elif op==0xD4: s.push2(s.r16(s.d+rd(k|pc))); s.pc+=1
            elif op in(0x54,0x44):
                db,sb=rd(k|pc),rd(k|pc+1); t=1 if op==0x54 else -1; s.db=db; mk=0xFF if s.p&X else 0xFFFF
                for _ in range(s.a+1): s.wr(db<<16|s.y,rd(sb<<16|s.x)); s.x=s.x+t&mk; s.y=s.y+t&mk
                s.a=0xFFFF; s.pc+=2
            else: raise RuntimeError('op %02x at %06x'%(op,k|pc-1))
        s.count+=n; s.s=s0; return n
    def ex(s,n,m,ix):
        if m=='r':
            v=s.rd(s.k|s.pc); s.pc+=1; f,q=WHEN[n]
            if s.p&f==q: v-=(v&128)*2; s.pc=s.pc+v&0xFFFF
            return
        if m=='rl': v=s.r16(s.k|s.pc); s.pc=s.pc+2+v&0xFFFF; return
        w=not s.p&(X if ix else M); mk=0xFFFF if w else 0xFF
        if m=='A': a=None; v=s.a&mk
        elif m[0]=='#': a=s.k|s.pc; s.pc+=2 if w else 1; v=s.r16(a) if w else s.rd(a)
        else:
            a=s.addr(m)
            if n[:2]!='ST': v=s.r16(a) if w else s.rd(a)
        if n in('LDA','LDX','LDY'):
            s.nz(v,w)
            if n=='LDX': s.x=v
            elif n=='LDY': s.y=v
            else: s.a=v if w else s.a&0xFF00|v
            return
        if n[:2]=='ST':
            v=s.a if n=='STA' else 0 if n=='STZ' else s.x if n=='STX' else s.y; s.wr(a,v&255)
            if w: s.wr(a+1,v>>8)
            return
        if n in('CMP','CPX','CPY'):
            q=((s.a if n=='CMP' else s.x if n=='CPX' else s.y)&mk)-v; s.p=s.p&~C|(C if q>=0 else 0); s.nz(q&mk,w); return
        A=s.a&mk
        if n in('ORA','AND','EOR','ADC','SBC'):
            if n=='ORA': q=A|v
            elif n=='AND': q=A&v
            elif n=='EOR': q=A^v
            else:
                if s.p&D_: raise RuntimeError('decimal')
                if n=='SBC': v^=mk
                q=A+v+(s.p&C); top=mk+1>>1; s.p=s.p&~(C|V)|(C if q>mk else 0)|(V if ~(A^v)&(A^q)&top else 0); q&=mk
            s.nz(q,w); s.a=q if w else s.a&0xFF00|q; return
        if n=='BIT':
            s.p=s.p&~Z|(0 if A&v else Z)
            if m[0]!='#': top=mk+1>>1; s.p=s.p&~(N|V)|(N if v&top else 0)|(V if v&top>>1 else 0)
            return
        if n in('TSB','TRB'): s.p=s.p&~Z|(0 if A&v else Z); q=v|A if n=='TSB' else v&~A
        else:
            c=s.p&C; top=mk+1>>1
            if n=='INC': q=v+1&mk
            elif n=='DEC': q=v-1&mk
            else:
                if n=='ASL': o=v&top; q=v<<1&mk
                elif n=='ROL': o=v&top; q=v<<1&mk|c
                elif n=='LSR': o=v&1; q=v>>1
                else: o=v&1; q=v>>1|(top if c else 0)
                s.p=s.p&~C|(C if o else 0)
            s.nz(q,w)
        if a is None: s.a=q if w else s.a&0xFF00|q
        else:
            s.wr(a,q&255)
            if w: s.wr(a+1,q>>8)
    def im(s,o):
        wm,wx=not s.p&M,not s.p&X; mx=0xFFFF if wx else 0xFF
        if o in('INX','DEX','INY','DEY'):
            r=o[2].lower(); v=getattr(s,r)+(1 if o[0]=='I' else -1)&mx; setattr(s,r,v); s.nz(v,wx)
        elif o in('TAX','TAY'): v=s.a&mx; setattr(s,o[2].lower(),v); s.nz(v,wx)
        elif o in('TXA','TYA'):
            v=getattr(s,o[1].lower())
            if wm: s.a=v
            else: v&=255; s.a=s.a&0xFF00|v
            s.nz(v,wm)
        elif o=='TXY': s.y=s.x; s.nz(s.y,wx)
        elif o=='TYX': s.x=s.y; s.nz(s.x,wx)
        elif o=='TSX': s.x=s.s&mx; s.nz(s.x,wx)
        elif o=='TXS': s.s=s.x
        elif o=='TCS': s.s=s.a
        elif o=='TSC': s.a=s.s; s.nz(s.a,1)
        elif o=='TCD': s.d=s.a; s.nz(s.a,1)
        elif o=='TDC': s.a=s.d; s.nz(s.a,1)
        elif o=='XBA': s.a=s.a>>8|(s.a&255)<<8; s.nz(s.a&255,0)
        elif o=='PHA': s.push2(s.a) if wm else s.push(s.a)
        elif o=='PLA':
            v=s.pull2() if wm else s.pull(); s.a=v if wm else s.a&0xFF00|v; s.nz(v,wm)
        elif o in('PHX','PHY'): v=getattr(s,o[2].lower()); s.push2(v) if wx else s.push(v)
        elif o in('PLX','PLY'): v=s.pull2() if wx else s.pull(); setattr(s,o[2].lower(),v); s.nz(v,wx)
        elif o=='PHP': s.push(s.p)
        elif o=='PLP': s.setp(s.pull())
        elif o=='PHB': s.push(s.db)
        elif o=='PLB': s.db=s.pull(); s.nz(s.db,0)
        elif o=='PHK': s.push(s.k>>16)
        elif o=='PHD': s.push2(s.d)
        elif o=='PLD': s.d=s.pull2(); s.nz(s.d,1)
        elif o=='CLC': s.p&=~C
        elif o=='SEC': s.p|=C
        elif o=='CLD': s.p&=~D_
        elif o=='SED': s.p|=D_
        elif o=='CLI': s.p&=~I
        elif o=='SEI': s.p|=I
        elif o=='CLV': s.p&=~V
