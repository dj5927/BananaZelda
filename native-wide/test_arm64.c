/* ARM64/native libretro smoke test. Uses only a locally prepared profile. */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <dlfcn.h>
#include "libretro.h"
static unsigned long frames, audioframes;
static unsigned w,h,pitch;
static uint16_t buttons;
static bool wrammap;
static unsigned edge_nonblack, center_nonblack;
static const char *view="16:9";
static bool env(unsigned cmd, void *data) {
  if(cmd==RETRO_ENVIRONMENT_GET_VARIABLE) {
    ((struct retro_variable *)data)->value=view;return true;
  }
  if(cmd==RETRO_ENVIRONMENT_SET_MEMORY_MAPS) {
    const struct retro_memory_map *m=data;
    for(unsigned i=0;i<m->num_descriptors;i++)
      if(m->descriptors[i].start==0x7e0000&&m->descriptors[i].len==0x20000)wrammap=true;
    return true;
  }
  return cmd==RETRO_ENVIRONMENT_SET_PIXEL_FORMAT||cmd==RETRO_ENVIRONMENT_SET_VARIABLES;
}
static unsigned title_min_coverage=~0u;
static void video(const void *data,unsigned width,unsigned height,size_t stride) {
  if(!data)return;
  frames++; w=width;h=height;pitch=stride;
  if(w==398 && h==224) {
    if(frames>=632 && frames<=664) {
      unsigned coverage=0;
      for(unsigned y=50;y<152;y++) {
        const uint32_t *p=(const uint32_t*)((const uint8_t*)data+y*stride);
        for(unsigned x=71+32;x<71+224;x++)coverage+=(p[x]&0xffffff)!=0;
      }
      if(coverage<title_min_coverage)title_min_coverage=coverage;
    }
    unsigned en=0,cn=0;
    for(unsigned y=40;y<h;y+=4) {
      const uint32_t *p=(const uint32_t *)((const uint8_t*)data+y*stride);
      for(unsigned x=0;x<w;x+=4) {
        if(p[x]&0xffffff) {
          if(x<71||x>=327)en++;else cn++;
        }
      }
    }
    edge_nonblack=en;center_nonblack=cn;
  }
}
static void audio(int16_t l,int16_t r){(void)l;(void)r;audioframes++;}
static size_t batch(const int16_t *p,size_t n){(void)p;audioframes+=n;return n;}
static void poll(void){}
static int16_t analog_x,analog_y;
static int16_t input(unsigned p,unsigned d,unsigned i,unsigned k){
  if(p!=0)return 0;
  if(d==RETRO_DEVICE_ANALOG && i==RETRO_DEVICE_INDEX_ANALOG_LEFT)
    return k==RETRO_DEVICE_ID_ANALOG_X?analog_x:k==RETRO_DEVICE_ID_ANALOG_Y?analog_y:0;
  return d==RETRO_DEVICE_JOYPAD&&k<12&&((buttons>>k)&1);
}
static void (*run)(void);
static void step(unsigned n,uint16_t mask){buttons=mask;for(unsigned i=0;i<n;i++)run();buttons=0;}
static void pulse(unsigned k){step(2,1u<<k);step(90,0);}
static unsigned word(const uint8_t *p,unsigned a){return p[a]|p[a+1]<<8;}
#define LOAD(name,type) type name=(type)dlsym(lib,#name);if(!name){fprintf(stderr,"missing %s\n",#name);return 3;}
typedef void (*vvoid)(void);
typedef void (*setenv_t)(retro_environment_t);
typedef void (*setvideo_t)(retro_video_refresh_t);
typedef void (*setaudio_t)(retro_audio_sample_t);
typedef void (*setbatch_t)(retro_audio_sample_batch_t);
typedef void (*setpoll_t)(retro_input_poll_t);
typedef void (*setinput_t)(retro_input_state_t);
typedef bool (*load_t)(const struct retro_game_info*);
typedef void *(*mem_t)(unsigned);
typedef size_t (*size_tfn)(unsigned);
typedef size_t (*serialize_size_t)(void);
typedef bool (*serialize_t)(void*,size_t);
typedef bool (*unserialize_t)(const void*,size_t);
int main(int argc,char **argv){
  if(argc!=3)return 2;
  void *lib=dlopen(argv[1],RTLD_NOW);
  if(!lib){fprintf(stderr,"%s\n",dlerror());return 3;}
  LOAD(retro_set_environment,setenv_t) LOAD(retro_set_video_refresh,setvideo_t)
  LOAD(retro_set_audio_sample,setaudio_t) LOAD(retro_set_audio_sample_batch,setbatch_t)
  LOAD(retro_set_input_poll,setpoll_t) LOAD(retro_set_input_state,setinput_t)
  LOAD(retro_init,vvoid) LOAD(retro_deinit,vvoid) LOAD(retro_unload_game,vvoid)
  LOAD(retro_load_game,load_t) LOAD(retro_get_memory_data,mem_t) LOAD(retro_get_memory_size,size_tfn)
  LOAD(retro_run,vvoid)
  LOAD(retro_serialize_size,serialize_size_t) LOAD(retro_serialize,serialize_t) LOAD(retro_unserialize,unserialize_t)
  run=retro_run;
  retro_set_environment(env);retro_set_video_refresh(video);
  retro_set_audio_sample(audio);retro_set_audio_sample_batch(batch);
  retro_set_input_poll(poll);retro_set_input_state(input);retro_init();
  struct retro_game_info g={.path=argv[2]};
  if(!retro_load_game(&g))return 4;
  uint8_t *ram=retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
  if(!ram||retro_get_memory_size(RETRO_MEMORY_SYSTEM_RAM)!=0x20000||
     retro_get_memory_size(RETRO_MEMORY_SAVE_RAM)!=0x2000||!wrammap)return 5;
  step(720,0);
  if(w!=398||h!=224||pitch!=1592||audioframes!=frames*735)return 6;
  if(title_min_coverage<=6000 || title_min_coverage==~0u)return 17;
  printf("PASS ARM64 title merge minimum visible pixels %u\n",title_min_coverage);
  unsigned keys[]={3,3,3,8,8,8,8,8,8,3,3,3};
  for(unsigned i=0;i<12;i++){pulse(keys[i]);if(ram[0x10]==7||ram[0x10]==9||ram[0x10]==14)break;}
  step(900,0);
  unsigned k[]={8,0,3,1,9};
  for(unsigned i=0;i<26;i++){step(2,1u<<k[i%5]);step(120,0);}
  unsigned bx=word(ram,0x22),by=word(ram,0x20);
  step(90,1u<<4);
  unsigned ax=word(ram,0x22),ay=word(ram,0x20);
  if(bx==ax&&by==ay)return 7;
  size_t statesize=retro_serialize_size();
  if(statesize){
    uint8_t *state=malloc(statesize);
    if(!state || !retro_serialize(state,statesize))return 9;
    step(90,1u<<5);unsigned cx=word(ram,0x22),cy=word(ram,0x20);
    if(cx==ax&&cy==ay)return 10;
    state[statesize-1]^=1;
    if(retro_unserialize(state,statesize)||word(ram,0x22)!=cx||word(ram,0x20)!=cy)return 11;
    state[statesize-1]^=1;
    if(!retro_unserialize(state,statesize)||word(ram,0x22)!=ax||word(ram,0x20)!=ay)return 12;
    step(90,1u<<5);
    if(word(ram,0x22)!=cx||word(ram,0x20)!=cy||!retro_unserialize(state,statesize))return 13;
    analog_y=28000;step(90,0);analog_y=0;
    if(word(ram,0x22)!=cx||word(ram,0x20)!=cy||!retro_unserialize(state,statesize))return 14;
    // Below threshold must be equivalent to an idle stick.
    step(90,0);unsigned nx=word(ram,0x22),ny=word(ram,0x20);
    if(!retro_unserialize(state,statesize))return 15;
    analog_x=8000;analog_y=-8000;step(90,0);analog_x=analog_y=0;
    if(word(ram,0x22)!=nx||word(ram,0x20)!=ny||!retro_unserialize(state,statesize))return 16;
    printf("PASS ARM64 raw left-stick and deadzone\n");
    free(state);printf("PASS state restore %zu bytes\n",statesize);
  }
  step(19,1u<<7);step(180,1u<<5);
  unsigned module=ram[0x10];
  size_t nz=0;uint8_t *sram=retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
  for(unsigned i=0;i<8192;i++)nz+=sram[i]!=0;
  printf("ARM64 smoke frames=%lu view=%ux%u WRAM=128KiB SRAM=8KiB nonzero=%zu movement=%u,%u->%u,%u module=%u edges=%u center=%u\n",
         frames,w,h,nz,bx,by,ax,ay,module,edge_nonblack,center_nonblack);
  bool ok=module==9&&edge_nonblack>400&&center_nonblack>400&&audioframes==frames*735;
  retro_unload_game();retro_deinit();dlclose(lib);
  return ok?0:8;
}
