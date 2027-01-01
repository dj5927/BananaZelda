/* Local test: only numerical audio statistics, no audio exported.
 * Synthetic constant PCM fixtures are deliberately not music. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>
#include <dlfcn.h>
#include <unistd.h>
#include "libretro.h"
static uint64_t frames, marked, nonzero, last_marked, near_marked, last_error, last_energy, video_hash=14695981039346656037ULL;
static unsigned current_frame;
static uint16_t keys;
static bool env(unsigned cmd,void *p) {
  if(cmd==RETRO_ENVIRONMENT_GET_VARIABLE){((struct retro_variable*)p)->value="4:3";return true;}
  return cmd==RETRO_ENVIRONMENT_SET_PIXEL_FORMAT||cmd==RETRO_ENVIRONMENT_SET_VARIABLES||cmd==RETRO_ENVIRONMENT_SET_MEMORY_MAPS;
}
static void video(const void *p,unsigned w,unsigned h,size_t pitch) {
  for(unsigned y=0;y<h;y++){const uint32_t *row=(const uint32_t*)((const char*)p+y*pitch);for(unsigned x=0;x<w;x++)video_hash=(video_hash^(row[x]&0xffffff))*1099511628211ULL;}
}
static size_t batch(const int16_t *p,size_t n) {
  frames+=n;for(size_t i=0;i<n;i++){int error=abs(p[i*2]-1234)+abs(p[i*2+1]+2345);if(!error){marked++;if(current_frame>=1100)last_marked++;}if(current_frame>=1100){last_error+=error;last_energy+=abs(p[i*2])+abs(p[i*2+1]);if(error<32)near_marked++;}if(p[i*2]||p[i*2+1])nonzero++;}return n;
}
static void poll(void){}
static int16_t input(unsigned p,unsigned d,unsigned i,unsigned k){return !p && d==RETRO_DEVICE_JOYPAD && k<12 && (keys&(1u<<k));}
#define LOAD(name,type) type name=(type)dlsym(lib,#name);if(!name){fprintf(stderr,"missing %s\n",#name);return 3;}
typedef void (*vvoid)(void);
typedef void (*env_t)(retro_environment_t);
typedef void (*video_t)(retro_video_refresh_t);
typedef void (*batch_t)(retro_audio_sample_batch_t);
typedef void (*poll_t)(retro_input_poll_t);
typedef void (*input_t)(retro_input_state_t);
typedef bool (*load_t)(const struct retro_game_info*);
typedef void *(*mem_t)(unsigned);
typedef size_t (*size_tfn)(void);
typedef bool (*save_t)(void*,size_t);
typedef bool (*restore_t)(const void*,size_t);
int main(int argc,char **argv){
  if(argc!=4 && argc!=5 && argc!=6)return 2;
  void *lib=dlopen(argv[1],RTLD_NOW);if(!lib){fprintf(stderr,"%s\n",dlerror());return 3;}
  LOAD(retro_set_environment,env_t) LOAD(retro_set_video_refresh,video_t)
  LOAD(retro_set_audio_sample_batch,batch_t) LOAD(retro_set_input_poll,poll_t) LOAD(retro_set_input_state,input_t)
  LOAD(retro_init,vvoid) LOAD(retro_deinit,vvoid) LOAD(retro_unload_game,vvoid) LOAD(retro_run,vvoid)
  LOAD(retro_load_game,load_t) LOAD(retro_get_memory_data,mem_t)
  LOAD(retro_serialize_size,size_tfn) LOAD(retro_serialize,save_t) LOAD(retro_unserialize,restore_t)
  retro_set_environment(env);retro_set_video_refresh(video);retro_set_audio_sample_batch(batch);
  retro_set_input_poll(poll);retro_set_input_state(input);retro_init();
  struct retro_game_info g={.path=argv[2]};if(!retro_load_game(&g))return 4;
  uint8_t *ram=retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
  size_t n=retro_serialize_size();void *state=malloc(n);if(!state||!n)return 5;
  for(unsigned f=0;f<1161;f++){
    current_frame=f;
    keys=(f==1029||f==1030)?1u<<RETRO_DEVICE_ID_JOYPAD_START:0;retro_run();
    // Only an explicitly passed synthetic QA fixture may be truncated.
    if(f==400 && argc==5 && !strcmp(argv[3],"truncated")){
      static const unsigned char fixture_header[]={ 'M','S','U','1',0x22,0x56,0,0,0xd2,0x04,0xd7,0xf6 };
      unsigned char header[sizeof fixture_header];
      FILE *fp=fopen(argv[4],"rb");
      if(!fp)return 9;
      size_t got=fread(header,1,sizeof header,fp);fclose(fp);
      if(got!=sizeof header || memcmp(header,fixture_header,sizeof header) || truncate(argv[4],8))return 9;
    }
    if(f==800){
      if(!retro_serialize(state,n))return 6;
      if(argc==6){
        bool save=!strcmp(argv[4],"save");FILE *fp=fopen(argv[5],save?"wb":"rb");
        if(!fp)return 6;
        size_t got=save?fwrite(state,1,n,fp):fread(state,1,n,fp);
        if(fclose(fp)||got!=n)return 6;
      }
      if(!retro_unserialize(state,n))return 6;
    }
  }
  printf("mode=%s audio_frames=%llu synthetic_marker=%llu last_marker=%llu near_marker=%llu last_error=%llu last_energy=%llu nonzero=%llu module=%u sub=%u pixels=%016llx state=%zu\n",argv[3],
    (unsigned long long)frames,(unsigned long long)marked,(unsigned long long)last_marked,(unsigned long long)near_marked,(unsigned long long)last_error,(unsigned long long)last_energy,(unsigned long long)nonzero,
    ram[0x10],ram[0x11],(unsigned long long)video_hash,n);
  bool valid=!strcmp(argv[3],"valid"), truncated=!strcmp(argv[3],"truncated"), silent=!strcmp(argv[3],"empty")||!strcmp(argv[3],"corrupt")||truncated;
  int ok=frames==1161ULL*735 && ram[0x10]==1 &&
    (valid?marked>10000 && near_marked>10000:truncated?marked>10000 && last_energy<44835*32:marked==0) &&
    (!silent || last_energy<44835*32);
  free(state);retro_unload_game();retro_deinit();dlclose(lib);return ok?0:7;
}
