/* Local target-core title benchmark; no screenshots or audio written.
 * Usage: test_title_perf CORE LOCAL_DAT VIEW
 * The caller optionally supplies BANANA_ZELDA_TITLE_FILE. */
#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdlib.h>
#include <time.h>
#include <string.h>
#include <dlfcn.h>
#include "libretro.h"
static const char *view;
static const uint8_t *picture;
static unsigned width,height;static size_t pitch;
static uint64_t total_hash=14695981039346656037ULL,merge_hash=14695981039346656037ULL;
static uint64_t elapsed[1400], merge_times[300];
static unsigned count, merges;static bool press_start;
static bool env(unsigned cmd,void *p){
    if(cmd==RETRO_ENVIRONMENT_GET_VARIABLE){((struct retro_variable*)p)->value=view;return true;}
    return cmd==RETRO_ENVIRONMENT_SET_PIXEL_FORMAT||cmd==RETRO_ENVIRONMENT_SET_VARIABLES||cmd==RETRO_ENVIRONMENT_SET_MEMORY_MAPS;
}
static void video(const void *p,unsigned w,unsigned h,size_t s){picture=p;width=w;height=h;pitch=s;}
static void audio(int16_t l,int16_t r){(void)l;(void)r;}
static size_t batch(const int16_t *p,size_t n){(void)p;return n;}
static void poll(void){}
static int16_t input(unsigned p,unsigned d,unsigned i,unsigned k){(void)i;return p==0&&d==RETRO_DEVICE_JOYPAD&&k==RETRO_DEVICE_ID_JOYPAD_START&&press_start;}
static uint64_t now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return (uint64_t)t.tv_sec*1000000000+(uint64_t)t.tv_nsec;}
static int cmp(const void *a,const void *b){uint64_t x=*(const uint64_t*)a,y=*(const uint64_t*)b;return (x>y)-(x<y);}
static uint64_t hash_frame(uint64_t hash){
    for(unsigned y=0;y<height;y++){
        const uint32_t *p=(const uint32_t*)(picture+y*pitch);
        for(unsigned x=0;x<width;x++)hash=(hash^(p[x]&0xffffff))*1099511628211ULL;
    }
    return hash;
}
#define LOAD(name,type) type name=(type)dlsym(lib,#name); if(!name){fprintf(stderr,"missing %s\n",#name);return 3;}
typedef void (*vvoid)(void);
typedef void (*setenv_t)(retro_environment_t);
typedef void (*setvideo_t)(retro_video_refresh_t);
typedef void (*setaudio_t)(retro_audio_sample_t);
typedef void (*setbatch_t)(retro_audio_sample_batch_t);
typedef void (*setpoll_t)(retro_input_poll_t);
typedef void (*setinput_t)(retro_input_state_t);
typedef bool (*load_t)(const struct retro_game_info*);
typedef void *(*mem_t)(unsigned);
int main(int argc,char **argv){
    if(argc!=4)return 2;view=argv[3];
    void *lib=dlopen(argv[1],RTLD_NOW);if(!lib){fprintf(stderr,"%s\n",dlerror());return 3;}
    LOAD(retro_set_environment,setenv_t) LOAD(retro_set_video_refresh,setvideo_t)
    LOAD(retro_set_audio_sample,setaudio_t) LOAD(retro_set_audio_sample_batch,setbatch_t)
    LOAD(retro_set_input_poll,setpoll_t) LOAD(retro_set_input_state,setinput_t)
    LOAD(retro_init,vvoid) LOAD(retro_deinit,vvoid) LOAD(retro_unload_game,vvoid)
    LOAD(retro_load_game,load_t) LOAD(retro_get_memory_data,mem_t) LOAD(retro_run,vvoid)
    retro_set_environment(env);retro_set_video_refresh(video);retro_set_audio_sample(audio);retro_set_audio_sample_batch(batch);
    retro_set_input_poll(poll);retro_set_input_state(input);retro_init();
    struct retro_game_info g={.path=argv[2]};
    if(!retro_load_game(&g))return 4;
    uint8_t *ram=retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);if(!ram)return 5;
    for(unsigned frame=0;frame<1161;frame++){
        if(frame==1029 || frame==1030)press_start=true;else press_start=false;
        uint64_t t=now();retro_run();t=now()-t;
        if(!picture)return 6;
        elapsed[count++]=t;
        total_hash=hash_frame(total_hash);
        if(ram[0x10]==0 && (ram[0x11]==5 || ram[0x11]==6)){
            if(merges>=300)return 7;
            merge_times[merges++]=t;merge_hash=hash_frame(merge_hash);
        }
    }
    if(merges!=103 || ram[0x10]!=1 || ram[0x11]!=5)return 8;
    uint64_t sum=0;for(unsigned i=0;i<merges;i++)sum+=merge_times[i];
    qsort(merge_times,merges,sizeof(*merge_times),cmp);
    printf("view=%s frames=%u merge=%u total_hash=%016llx merge_hash=%016llx avg_ms=%.3f p95_ms=%.3f\n",
        view,count,merges,(unsigned long long)total_hash,(unsigned long long)merge_hash,
        (double)sum/merges/1e6,(double)merge_times[(merges*95)/100]/1e6);
    retro_unload_game();retro_deinit();dlclose(lib);return 0;
}
