/* Generated into zelda_rtl.c, using the engine's existing savestate routines. */
typedef struct NativeStateCursor {
  uint8 *p;
  size_t left;
  bool valid;
} NativeStateCursor;
static void NativeCount(void *c, void *data, size_t n) {
  (void)data; *(size_t *)c += n;
}
size_t NativeStatePayloadSize(void) {
  size_t n=0; InternalSaveLoad(NativeCount,&n); return n;
}
static void NativeWrite(void *c,void *data,size_t n) {
  NativeStateCursor *s=c;
  if(n>s->left){s->valid=false;return;}
  memcpy(s->p,data,n);s->p+=n;s->left-=n;
}
static void NativeRead(void *c,void *data,size_t n) {
  NativeStateCursor *s=c;
  if(n>s->left){s->valid=false;return;}
  memcpy(data,s->p,n);s->p+=n;s->left-=n;
}
bool NativeStateSave(void *p,size_t n) {
  if(n!=NativeStatePayloadSize())return false;
  NativeStateCursor s={p,n,true};
  SaveSnesState(NativeWrite,&s);
  return s.valid && !s.left;
}
bool NativeStateLoad(const void *p,size_t n) {
  if(n!=NativeStatePayloadSize())return false;
  NativeStateCursor s={(uint8 *)p,n,true};
  LoadSnesState(NativeRead,&s);
  if(!s.valid || s.left)return false;
  ByteArray_Destroy(&state_recorder.log);
  ByteArray_Destroy(&state_recorder.base_snapshot);
  memset(&state_recorder,0,sizeof(state_recorder));
  return true;
}
