/* Native Zelda3 libretro frontend for BananaZelda. No SNES or 3DS CPU
 * emulation is attached. Engine: snesrev/zelda3 and drillerboys-beep v3.2-KR1.
 * This glue is MIT; upstream engine and libretro header retain their notices. */
#include "libretro.h"
#include <SDL.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "types.h"
#include "config.h"
#include "util.h"
#include "assets.h"
#include "features.h"
#include "zelda_rtl.h"
#include "variables.h"
#include "audio.h"
#include "spc_player.h"
#include "snes/ppu.h"
#include "snes/dma.h"
#include "snes/dsp.h"

const uint8 *g_asset_ptrs[kNumberOfAssets];
uint32 g_asset_sizes[kNumberOfAssets];

static retro_environment_t env_cb;
static retro_video_refresh_t video_cb;
static retro_audio_sample_t audio_cb;
static retro_audio_sample_batch_t batch_cb;
static retro_input_poll_t input_poll;
static retro_input_state_t input_state;
static bool loaded, used;
bool g_ss_hide_hud = false;
static uint8 *asset_buf;
static size_t state_payload;
static uint64 profile_hash;
extern size_t NativeStatePayloadSize(void);
extern bool NativeStateSave(void *,size_t);
extern bool NativeStateLoad(const void *,size_t);
static unsigned width = 398, height = 224, render_flags, extra = 71;
static float aspect = 16.0f / 9.0f;
static uint32 pixels[(256 + 2 * kPpuExtraLeftRight) * 240];
static int16 samples[735 * 2];
#include "native_title.inc"
/* An isolated frontend command mailbox, neither WRAM nor SRAM and never
 * serialized. RA SRAM/state layouts are unchanged. */
#define ITEM_MAILBOX_ADDR 0x1100000u
static uint8_t item_mailbox[16];
static uint32_t native_frame_ticks;
static struct retro_memory_descriptor maps[3];
extern uint8 NativeHudEquip(uint8 item,uint8 expected);
static void item_mailbox_reset(void) {
    memset(item_mailbox,0,sizeof(item_mailbox));
    memcpy(item_mailbox,"BZIT",4);item_mailbox[4]=1;
    item_mailbox[13]=(uint8_t)native_frame_ticks;
    item_mailbox[14]=(uint8_t)(native_frame_ticks>>8);
    item_mailbox[15]=(uint8_t)(native_frame_ticks>>16);
}
static void item_mailbox_refresh(void) {
    uint8 item=hud_cur_item;
    item_mailbox[11]=item;
    item_mailbox[12]=(item>0&&item<=20)?(&link_item_bow)[item-1]:0;
}
static void item_mailbox_dispatch(unsigned mask) {
    // Request fields [5]=seq,[6]=Y slot,[7]=expected current inventory byte,
    // [8]=commit marker. Only acknowledge after validating on the game thread.
    if(item_mailbox[8]!=0xA5)return;
    uint8 seq=item_mailbox[5], item=item_mailbox[6], value=item_mailbox[7];
    item_mailbox[8]=0;
    const unsigned busy=(1u<<RETRO_DEVICE_ID_JOYPAD_Y)|(1u<<RETRO_DEVICE_ID_JOYPAD_START)|
                        (1u<<RETRO_DEVICE_ID_JOYPAD_SELECT)|(1u<<RETRO_DEVICE_ID_JOYPAD_X);
    item_mailbox[10]=(mask&busy)?3:NativeHudEquip(item,value);
    item_mailbox_refresh();item_mailbox[9]=seq;
}

MemBlk FindInAssetArray(int a, int idx) {
    if (a < 0 || a >= kNumberOfAssets) return (MemBlk){0, 0};
    MemBlk bank = {g_asset_ptrs[a], g_asset_sizes[a]};
    // Modules 00-04 use the native USA title, file, copy, erase and name
    // layouts. JP tile indices are different. Select the matching UI bank
    // only during these modules, leaving gameplay graphics JP-KR.
    if ((a == 64 || a == 65) && main_module_index <= 4) {
        int count = a == 64 ? 108 : 115;
        if (idx >= 0 && idx < count) {
            MemBlk ui = FindIndexInMemblk(bank, idx + count);
            if (ui.ptr && ui.size) return ui;
        }
    }
    return FindIndexInMemblk(bank, idx);
}
void NORETURN Die(const char *s) { fprintf(stderr, "Zelda native: %s\n", s); abort(); }
// The native frontend calls audio and game logic serially on one thread.
void ZeldaApuLock(void) {}
void ZeldaApuUnlock(void) {}

static uint32 u32le(const uint8 *p) {
    return (uint32)p[0] | (uint32)p[1]<<8 | (uint32)p[2]<<16 | (uint32)p[3]<<24;
}
static bool load_assets(const struct retro_game_info *g) {
    const uint8 sig[] = { kAssets_Sig };
    const size_t header=88 + kNumberOfAssets * 4;
    size_t size = g->size;
    if (g->data && size && size <= 64u*1024u*1024u) {
        asset_buf = malloc(size);
        if (asset_buf) memcpy(asset_buf,g->data,size);
    } else if (g->path) {
        FILE *f=fopen(g->path,"rb");
        if(!f) return false;
        if(fseek(f,0,SEEK_END)!=0) {fclose(f);return false;}
        long n=ftell(f);
        if(n<=0 || n>64*1024*1024 || fseek(f,0,SEEK_SET)!=0){fclose(f);return false;}
        size=(size_t)n;asset_buf=malloc(size);
        if(!asset_buf || fread(asset_buf,1,size,f)!=size){fclose(f);free(asset_buf);asset_buf=NULL;return false;}
        fclose(f);
    }
    if (!asset_buf || size < header || memcmp(asset_buf,sig,48)!=0 ||
        u32le(asset_buf+80)!=kNumberOfAssets) goto bad;
    size_t off = header;
    uint32 keys=u32le(asset_buf+84);
    if(keys>size-off) goto bad;
    off+=keys;
    for (unsigned i=0;i<kNumberOfAssets;i++) {
        size_t n=u32le(asset_buf+88+4*i);
        off=(off+3)&~(size_t)3;
        if(off>size || n>size-off) goto bad;
        g_asset_ptrs[i]=asset_buf+off; g_asset_sizes[i]=(uint32)n; off+=n;
    }
    profile_hash=14695981039346656037ULL;
    for(size_t i=0;i<size;i++)profile_hash=(profile_hash^asset_buf[i])*1099511628211ULL;
    // Exact locally extracted Test 7 profile adds only original JP HUD text;
    // serialize under the prior content fingerprint (same engine/state layout).
    if(profile_hash==0x618ea4259ab67fbfULL) profile_hash=0x11a5bd05e91f2424ULL;
    return true;
bad:
    free(asset_buf);asset_buf=NULL;
    memset(g_asset_ptrs,0,sizeof(g_asset_ptrs));
    memset(g_asset_sizes,0,sizeof(g_asset_sizes));
    return false;
}

static void configure_view(void) {
    struct retro_variable v = {"bananazelda_native_view", NULL};
    extra=71;height=224;aspect=16.0f/9.0f;
    if (env_cb && env_cb(RETRO_ENVIRONMENT_GET_VARIABLE,&v) && v.value) {
        if (!strcmp(v.value,"5:3")) {extra=72;height=240;aspect=5.0f/3.0f;}
        else if (!strcmp(v.value,"4:3")) {extra=0;height=224;aspect=4.0f/3.0f;}
    }
    if(extra>kPpuExtraLeftRight)extra=kPpuExtraLeftRight;
    width=256+2*extra;
    g_config.extended_aspect_ratio=(uint8)extra;
    g_config.extend_y=height==240;
    g_config.features0=kFeatures0_SkipIntroOnKeypress | (extra ? (kFeatures0_ExtendScreen64|kFeatures0_WidescreenVisualFixes) : 0);
    g_wanted_zelda_features=g_config.features0;
    render_flags=kPpuRenderFlags_NewRenderer | (height==240?kPpuRenderFlags_Height240:0);
}

static void expose_maps(void) {
    memset(maps,0,sizeof(maps));
    maps[0].flags=RETRO_MEMDESC_SYSTEM_RAM; maps[0].ptr=g_zenv.ram;
    maps[0].start=0x7e0000;maps[0].len=0x20000;maps[0].addrspace="WRAM";
    maps[1].flags=RETRO_MEMDESC_SAVE_RAM; maps[1].ptr=g_zenv.sram;
    maps[1].start=0x1000000;maps[1].len=0x2000;maps[1].addrspace="SRAM";
    item_mailbox_reset();
    maps[2].ptr=item_mailbox;maps[2].start=ITEM_MAILBOX_ADDR;
    maps[2].len=sizeof(item_mailbox);maps[2].addrspace="BANANA_ITEMS";
    struct retro_memory_map m={maps,3};
    if(env_cb)env_cb(RETRO_ENVIRONMENT_SET_MEMORY_MAPS,&m);
}

unsigned retro_api_version(void) { return RETRO_API_VERSION; }
void retro_set_environment(retro_environment_t cb) {
    env_cb=cb;
    static const struct retro_variable options[]={
        {"bananazelda_native_view","View (restart required); 16:9|5:3|4:3"},
        {NULL,NULL}};
    if(cb)cb(RETRO_ENVIRONMENT_SET_VARIABLES,(void*)options);
}
void retro_set_video_refresh(retro_video_refresh_t cb){video_cb=cb;}
void retro_set_audio_sample(retro_audio_sample_t cb){audio_cb=cb;}
void retro_set_audio_sample_batch(retro_audio_sample_batch_t cb){batch_cb=cb;}
void retro_set_input_poll(retro_input_poll_t cb){input_poll=cb;}
void retro_set_input_state(retro_input_state_t cb){input_state=cb;}
void retro_set_controller_port_device(unsigned port,unsigned dev){(void)port;(void)dev;}
void retro_init(void) { SDL_InitSubSystem(SDL_INIT_TIMER); }
void retro_deinit(void) { SDL_QuitSubSystem(SDL_INIT_TIMER); }
void retro_get_system_info(struct retro_system_info *i) {
    memset(i,0,sizeof(*i));i->library_name="BananaZelda Native Wide";
    i->library_version="0.1-experimental";i->valid_extensions="dat";i->need_fullpath=false;
}
void retro_get_system_av_info(struct retro_system_av_info *i) {
    memset(i,0,sizeof(*i));i->geometry.base_width=width;i->geometry.base_height=height;
    i->geometry.max_width=256+2*kPpuExtraLeftRight;i->geometry.max_height=240;
    i->geometry.aspect_ratio=aspect;i->timing.fps=60;i->timing.sample_rate=44100;
}
bool retro_load_game(const struct retro_game_info *g) {
    if(used || !g || !load_assets(g)) return false;
    enum retro_pixel_format format=RETRO_PIXEL_FORMAT_XRGB8888;
    if(!env_cb || !env_cb(RETRO_ENVIRONMENT_SET_PIXEL_FORMAT,&format)) {
        free(asset_buf);asset_buf=NULL;return false;
    }
    memset(&g_config,0,sizeof(g_config));
    g_config.audio_freq=44100;g_config.audio_channels=2;g_config.audio_samples=2048;
    configure_view();
    ZeldaInitialize();
    g_zenv.ppu->extraLeftRight=extra;
    ZeldaSetWidescreenEdgeMode(extra ? 1 : 0);
    const char *msu=getenv("BANANA_ZELDA_MSU_PREFIX");
    g_config.msu_path=msu;
    g_config.msuvolume=100;
    g_config.resume_msu=true;
    ZeldaEnableMsu(msu && *msu ? kMsuEnabled_Msu : 0);
    // Base assets have English. Optional locally extracted Korean blocks add "ko".
    const char *lang=NULL;
    for(int i=0;i<64;i++){
        MemBlk m=kDialogueMap(i);
        if(!m.ptr)break;
        MemBlk name=FindIndexInMemblk(m,0);
        if(name.ptr && name.size==4 && !memcmp(name.ptr,"jpkr",4)){lang="jpkr";break;}
        if(name.ptr && name.size==2 && !memcmp(name.ptr,"ko",2))lang="ko";
    }
    ZeldaSetLanguage(lang);
    NativeTitleLoad();
    expose_maps();
    loaded=used=true;
    state_payload=(lang && !strcmp(lang,"jpkr"))?NativeStatePayloadSize():0;
    fprintf(stderr,"BananaZelda Native: %ux%u; language %s\n",width,height,lang?lang:"en");
    return true;
}
bool retro_load_game_special(unsigned t,const struct retro_game_info *i,size_t n){(void)t;(void)i;(void)n;return false;}
void retro_reset(void) {if(loaded){item_mailbox_reset();ZeldaReset(true);}}
void retro_run(void) {
    if(!loaded)return;
    if(input_poll)input_poll();
    unsigned mask=0;
    if(input_state) {
        for(unsigned b=0;b<12;b++) if(input_state(0,RETRO_DEVICE_JOYPAD,0,b)) mask|=1u<<b;
        // The original SNES uses a digital D-pad. Read the left stick as
        // digital directions as well, even when the frontend does not map it.
        // Physical D-pad takes precedence on each axis; neutral stick drift
        // below 0.40 of full scale never generates a direction.
        const unsigned horizontal=(1u<<RETRO_DEVICE_ID_JOYPAD_LEFT)|(1u<<RETRO_DEVICE_ID_JOYPAD_RIGHT);
        const unsigned vertical=(1u<<RETRO_DEVICE_ID_JOYPAD_UP)|(1u<<RETRO_DEVICE_ID_JOYPAD_DOWN);
        int x=input_state(0,RETRO_DEVICE_ANALOG,RETRO_DEVICE_INDEX_ANALOG_LEFT,RETRO_DEVICE_ID_ANALOG_X);
        int y=input_state(0,RETRO_DEVICE_ANALOG,RETRO_DEVICE_INDEX_ANALOG_LEFT,RETRO_DEVICE_ID_ANALOG_Y);
        if(!(mask&horizontal)) {
            if(x < -13107) mask|=1u<<RETRO_DEVICE_ID_JOYPAD_LEFT;
            else if(x > 13107) mask|=1u<<RETRO_DEVICE_ID_JOYPAD_RIGHT;
        }
        if(!(mask&vertical)) {
            if(y < -13107) mask|=1u<<RETRO_DEVICE_ID_JOYPAD_UP;
            else if(y > 13107) mask|=1u<<RETRO_DEVICE_ID_JOYPAD_DOWN;
        }
    }
    item_mailbox_dispatch(mask);
    ZeldaRunFrame((int)mask);
    item_mailbox_refresh();
    // 24-bit heartbeat independent of game mode and save data. The lower
    // Banana menu reads it to verify actual pause/resume, never guesses.
    ++native_frame_ticks;
    item_mailbox[13]=(uint8_t)native_frame_ticks;
    item_mailbox[14]=(uint8_t)(native_frame_ticks>>8);
    item_mailbox[15]=(uint8_t)(native_frame_ticks>>16);
    unsigned flags=render_flags;
    // The USA title's BG2/subscreen composition needs the per-pixel
    // reference path during the sword/logo merge. The original JP title
    // overlay clears that USA-only BG2 and supplies the matching local
    // map/OBJ/palette. Its complete output is identical with the fast
    // whole-line renderer at 4:3, 5:3 and 16:9. Keep the old fallback
    // only when no validated Japanese title sidecar is active.
    bool title_merge=main_module_index==0 && (submodule_index==5 || submodule_index==6);
    bool title_visual=NativeTitleBegin();
    bool title_slow=title_merge && !title_visual;
    if(title_slow) flags&=~kPpuRenderFlags_NewRenderer;
    ZeldaDrawPpuFrame((uint8*)pixels,width*4,flags);
    if(title_visual) NativeTitleEnd();
    if(title_slow && extra) {
        // The reference renderer draws only native 256px. These two intro
        // phases have a solid backdrop/flash; extend the *matching* border
        // color into the existing margins without stretching the logo.
        for(unsigned y=0;y<height;y++) {
            uint32 *row=pixels+y*width;
            uint32 color=row[extra];
            if(color!=row[extra+255]) continue;
            for(unsigned x=0;x<extra;x++) {
                row[x]=color;
                row[extra+256+x]=color;
            }
        }
    }
    if(video_cb)video_cb(pixels,width,height,width*4);
    ZeldaRenderAudio(samples,735,2);
    if(batch_cb)batch_cb(samples,735);
    else if(audio_cb)for(unsigned i=0;i<735;i++)audio_cb(samples[2*i],samples[2*i+1]);
    ZeldaDiscardUnusedAudioFrames();
}
void retro_unload_game(void) {
    if(!loaded)return;
    extern void NativeCloseMsu(void);
    NativeCloseMsu();
    ZeldaShutdownPpuWorker();
    // The experiment allows one game per process. Release owned engine allocations.
    if(g_zenv.player){dsp_free(g_zenv.player->dsp);free(g_zenv.player);}
    if(g_zenv.dma)dma_free(g_zenv.dma);
    if(g_zenv.ppu)ppu_free(g_zenv.ppu);
    free(g_zenv.sram);free(asset_buf);asset_buf=NULL;
    memset(&g_zenv,0,sizeof(g_zenv));loaded=false;
}
unsigned retro_get_region(void){return RETRO_REGION_NTSC;}
void *retro_get_memory_data(unsigned id){
    if(!loaded)return NULL;
    return id==RETRO_MEMORY_SYSTEM_RAM?g_zenv.ram:id==RETRO_MEMORY_SAVE_RAM?g_zenv.sram:NULL;
}
size_t retro_get_memory_size(unsigned id){
    return !loaded?0:id==RETRO_MEMORY_SYSTEM_RAM?0x20000:id==RETRO_MEMORY_SAVE_RAM?0x2000:0;
}
void retro_cheat_reset(void){}
void retro_cheat_set(unsigned i,bool e,const char *s){(void)i;(void)e;(void)s;}
// Native JP-KR states have their own version, profile and view binding.
#define STATE_HEADER 32u
static void wr32(uint8 *p,uint32 v){for(unsigned i=0;i<4;i++)p[i]=(uint8)(v>>(i*8));}
static uint32 crc32(const uint8 *p,size_t n){uint32 c=0xffffffff;while(n--){c^=*p++;for(unsigned j=0;j<8;j++)c=(c>>1)^((0u-(c&1))&0xedb88320u);}return ~c;}
size_t retro_serialize_size(void){return loaded&&state_payload?STATE_HEADER+state_payload:0;}
bool retro_serialize(void *data,size_t size){
    if(!data||!state_payload||size!=retro_serialize_size())return false;
    uint8 *p=data;
    if(!NativeStateSave(p+STATE_HEADER,state_payload))return false;
    memcpy(p,"BZJPKR01",8);wr32(p+8,(uint32)profile_hash);wr32(p+12,(uint32)(profile_hash>>32));
    wr32(p+16,(uint32)state_payload);wr32(p+20,width);wr32(p+24,height);wr32(p+28,crc32(p+STATE_HEADER,state_payload));
    return true;
}
bool retro_unserialize(const void *data,size_t size){
    item_mailbox_reset();
    if(!data||!state_payload||size!=retro_serialize_size())return false;
    const uint8 *p=data;
    if(memcmp(p,"BZJPKR01",8)||u32le(p+8)!=(uint32)profile_hash||u32le(p+12)!=(uint32)(profile_hash>>32)||
       u32le(p+16)!=state_payload||u32le(p+20)!=width||u32le(p+24)!=height||u32le(p+28)!=crc32(p+STATE_HEADER,state_payload))return false;
    bool ok=NativeStateLoad(p+STATE_HEADER,state_payload);
    if(ok){g_zenv.ppu->extraLeftRight=extra;ZeldaSetWidescreenEdgeMode(extra?1:0);}
    return ok;
}
