/* Original JP-KR title visual overlay, loaded only from user's local ROM.
 * It is independent of the gameplay DAT and applied only around PPU drawing.
 * Original engine VRAM and save-state identity are restored after every draw. */
#define TITLE_WORDS 0x800
#define TITLE_BLANK 0x1ec
static bool title_visual_loaded;
static uint16 title_map[TITLE_WORDS];
static uint8 title_tiles[0x1000], title_obj_tiles[0x800];
static uint16 title_colors[21];
static uint16 title_saved_obj_tiles[0x400];
static uint16 title_saved_oam[0x110], title_saved_palette[0x100];
static uint16 title_saved_map[2][TITLE_WORDS];
static uint16 title_saved_tiles[TITLE_WORDS];

static void NativeTitleLoad(void) {
    title_visual_loaded = false;
    const char *path = getenv("BANANA_ZELDA_TITLE_FILE");
    if (!path || !*path) return;
    FILE *f = fopen(path, "rb");
    if (!f) { fprintf(stderr,"BananaZelda: title sidecar unavailable, using original native title\n"); return; }
    uint8 magic[8], map[2*TITLE_WORDS], colors[42];
    bool ok = fread(magic,1,sizeof magic,f)==sizeof magic &&
        !memcmp(magic,"BZTITLE2",8) &&
        fread(map,1,sizeof map,f)==sizeof map &&
        fread(title_tiles,1,sizeof title_tiles,f)==sizeof title_tiles &&
        fread(title_obj_tiles,1,sizeof title_obj_tiles,f)==sizeof title_obj_tiles &&
        fread(colors,1,sizeof colors,f)==sizeof colors &&
        fgetc(f)==EOF && !ferror(f);
    fclose(f);
    if (ok) for (unsigned i=0;i<TITLE_WORDS;i++) {
        uint16 v = map[i*2] | ((uint16)map[i*2+1]<<8);
        unsigned tile = v & 0x3ff;
        if ((tile < 0x100 || tile > 0x17f) && tile != TITLE_BLANK) {
            ok=false; break;
        }
        title_map[i]=v;
    }
    if (ok) for(unsigned i=0;i<21;i++) {
        uint16 v=colors[i*2] | ((uint16)colors[i*2+1]<<8);
        if(v&0x8000) {ok=false;break;}
        title_colors[i]=v;
    }
    title_visual_loaded=ok;
    fprintf(stderr,"BananaZelda: %s\n",ok?"local JP-KR title visual loaded":"invalid title sidecar; using original native title");
}
/* Layout derived from the original JP OAM (title sprites only).
 * Tile pixels and colors always come from the user's cartridge. */
static void TitleObj(uint8 *oam,unsigned i,uint8 x,uint8 y,uint8 tile,uint8 attr,uint8 ext) {
    if(i>=128)return;
    oam[4*i]=x; oam[4*i+1]=y; oam[4*i+2]=tile; oam[4*i+3]=attr;
    unsigned shift=(i&3)*2;
    oam[512+i/4]=(oam[512+i/4]&~(3u<<shift))|((ext&3)<<shift);
}
static void NativeTitleOam(void) {
    uint8 *dest=(uint8*)g_zenv.ppu->oam;
    const uint8 *src=(const uint8*)title_saved_oam;
    memset(dest,0,sizeof title_saved_oam);
    for(unsigned i=0;i<128;i++) dest[i*4+1]=0xf0;
    unsigned n=0;
    // Keep the engine's live sparkle (but not the USA sword).
    for(unsigned i=0;i<82;i++) {
        const uint8 *p=src+4*i;
        if(p[1]>=224 || (p[3]!=0x34 && p[3]!=0x38)) continue;
        unsigned ext=(src[512+i/4]>>((i&3)*2))&3;
        TitleObj(dest,n++,p[0],p[1],p[2],p[3],ext);
    }
    for(unsigned i=0;i<10;i++)
        TitleObj(dest,n++,88+8*i,184,(i<5?0x40:0x50)+(i%5),0x0a,0);
    if(submodule_index>=7) {
        for(unsigned i=0;i<6;i++)
            TitleObj(dest,n++,128+16*i,126,i<5?0x46+2*i:0x60,0x0c,2);
    }
    // Preserve live polyhedral animation, using the JP title's positioning
    // and priority. All other engine OAM remains untouched outside drawing.
    for(unsigned i=0;i<82;i++) {
        const uint8 *p=src+4*i;
        unsigned ext=(src[512+i/4]>>((i&3)*2))&3;
        if(p[1]>=224 || !(ext&2) || ((p[3]&0xcf)!=0x0b && (p[3]&0xcf)!=0x4b) ||
           p[2]<0x80 || p[2]>0xae) continue;
        TitleObj(dest,n++,p[0],p[1]-8,p[2],(p[3]&~0x30)|0x20,ext);
    }
}
static uint16 TitleColor(uint16 color,unsigned level) {
    uint16 result=0;
    for(unsigned shift=0;shift<=10;shift+=5)
        result|=((((color>>shift)&31)*level)>>5)<<shift;
    return result;
}
static void NativeTitlePalette(void) {
    static const unsigned starts[3]={2*16+9,6*16+9,14*16+9};
    unsigned fade=(uint8)palette_filter_countdown;
    // Original JP title colors approach their target by 5-bit components.
    unsigned level=submodule_index==5?(fade>=32?0:32-fade):31;
    if(level>31)level=31;
    for(unsigned p=0;p<3;p++)for(unsigned i=0;i<7;i++)
        g_zenv.ppu->cgram[starts[p]+i]=TitleColor(title_colors[p*7+i],p==2?31:level);
    g_zenv.ppu->colorMapDirty=true;
}
static bool NativeTitleBegin(void) {
    if (!title_visual_loaded || main_module_index != 0 ||
        submodule_index < 5 || submodule_index > 8)
        return false;
    uint16 *vram=g_zenv.vram;
    memcpy(title_saved_map[0],vram,sizeof title_saved_map[0]);
    memcpy(title_saved_map[1],vram+0x1000,sizeof title_saved_map[1]);
    memcpy(title_saved_tiles,vram+0x3000,sizeof title_saved_tiles);
    memcpy(title_saved_obj_tiles,vram+0x4400,sizeof title_saved_obj_tiles);
    memcpy(title_saved_oam,g_zenv.ppu->oam,sizeof title_saved_oam);
    memcpy(title_saved_palette,g_zenv.ppu->cgram,sizeof title_saved_palette);
    /* On the original JP intro, BG2 remains cleared and the title uses
     * BG1 entries with two 64-tile packs. Preserve all other VRAM, palette,
     * OAM and frame timing. The blank tile is transparent in both regions. */
    for(unsigned i=0;i<TITLE_WORDS;i++) vram[i]=TITLE_BLANK;
    memcpy(vram+0x1000,title_map,sizeof title_map);
    memcpy(vram+0x3000,title_tiles,sizeof title_tiles);
    memcpy(vram+0x4400,title_obj_tiles,sizeof title_obj_tiles);
    NativeTitleOam();
    NativeTitlePalette();
    return true;
}
static void NativeTitleEnd(void) {
    uint16 *vram=g_zenv.vram;
    memcpy(vram,title_saved_map[0],sizeof title_saved_map[0]);
    memcpy(vram+0x1000,title_saved_map[1],sizeof title_saved_map[1]);
    memcpy(vram+0x3000,title_saved_tiles,sizeof title_saved_tiles);
    memcpy(vram+0x4400,title_saved_obj_tiles,sizeof title_saved_obj_tiles);
    memcpy(g_zenv.ppu->oam,title_saved_oam,sizeof title_saved_oam);
    memcpy(g_zenv.ppu->cgram,title_saved_palette,sizeof title_saved_palette);
    g_zenv.ppu->colorMapDirty=true;
}
