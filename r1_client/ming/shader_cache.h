// One replaceable entry per shader. Include expansion is deliberately delegated
// to the compiler so editing any nested .hlsli invalidates the right entries.
typedef HRESULT (WINAPI *MakeBlob)(SIZE_T, ID3DBlob**);
typedef struct { unsigned long long source,bytecode,size; } ShaderRecord;
static UINT cachedShaders,compiledShaders;
static unsigned long long shaderHash(const void *bytes,SIZE_T count) {
    const BYTE *data=bytes;
    unsigned long long h=14695981039346656037ULL;
    for(SIZE_T i=0;i<count;i++)h=(h^data[i])*1099511628211ULL;
    return h;
}
static BOOL shaderLookup(HMODULE lib,const char *src,SIZE_T len,const char *path,
                         const char *entry,const char *target,char *file,
                         ShaderRecord *record,ID3DBlob **out) {
    pD3DPreprocess preprocess=(pD3DPreprocess)(void*)GetProcAddress(lib,"D3DPreprocess");
    MakeBlob create=(MakeBlob)(void*)GetProcAddress(lib,"D3DCreateBlob");
    ID3DBlob *expanded=NULL;
    if(!preprocess || !create || FAILED(preprocess(src,len,path,NULL,
        D3D_COMPILE_STANDARD_FILE_INCLUDE,&expanded,NULL)))return FALSE;
    record->source=shaderHash(expanded->lpVtbl->GetBufferPointer(expanded),
                              expanded->lpVtbl->GetBufferSize(expanded));
    expanded->lpVtbl->Release(expanded);
    const char *name=strrchr(path,'/');
    snprintf(file,160,"ming/cache/%s.%s.%s.cso",name?name+1:path,entry,target);
    record->source^=shaderHash(file,strlen(file));
    FILE *f=fopen(file,"rb");
    if(!f)return FALSE;
    ShaderRecord r;
    ID3DBlob *blob=NULL;
    BOOL valid=FALSE;
    if(fread(&r,sizeof(r),1,f)==1 && r.source==record->source && r.size>=32 &&
       r.size<=4*1024*1024 && SUCCEEDED(create(r.size,&blob))){
        void *p=blob->lpVtbl->GetBufferPointer(blob);
        valid=fread(p,1,r.size,f)==r.size && !memcmp(p,"DXBC",4) && shaderHash(p,r.size)==r.bytecode;
    }
    fclose(f);
    if(valid){ *out=blob; cachedShaders++; }
    else if(blob)blob->lpVtbl->Release(blob);
    return valid;
}
static void shaderStore(const char *file,ShaderRecord record,ID3DBlob *blob) {
    compiledShaders++;
    if(!*file)return;
    CreateDirectoryA("ming/cache",NULL);
    char temp[196];
    snprintf(temp,sizeof(temp),"%s.%lu.tmp",file,GetCurrentProcessId());
    FILE *f=fopen(temp,"wb");
    if(!f)return;
    void *p=blob->lpVtbl->GetBufferPointer(blob);
    record.size=blob->lpVtbl->GetBufferSize(blob);
    record.bytecode=shaderHash(p,record.size);
    BOOL saved=fwrite(&record,sizeof(record),1,f)==1 && fwrite(p,1,record.size,f)==record.size;
    if(fclose(f) || !saved || !MoveFileExA(temp,file,MOVEFILE_REPLACE_EXISTING))DeleteFileA(temp);
}
