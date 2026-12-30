// Checker for problem 207 (Efficient Sorting vs Jerry).
// usage: check <input> <contestant_output> <ref>   ; ref file: two integers "B H"
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;
typedef __int128 lll;

static void finish(double p, const char* msg){
    if(!(p>=0)) p=0;
    if(p>100) p=100;
    if(msg && *msg) printf("%s\n", msg);
    printf("POINTS %.6f\n", p);
    exit(0);
}
static void bad(const char* msg){ finish(0, msg); }

// --- bounded token reader ---
struct Reader {
    FILE* f; static const size_t BS=1<<16; unsigned char buf[BS]; size_t len=0,pos=0; size_t total=0; size_t cap;
    bool eof=false;
    Reader(FILE* ff,size_t c):f(ff),cap(c){}
    int get(){
        if(pos==len){ if(eof) return -1; len=fread(buf,1,BS,f); pos=0; if(len==0){eof=true;return -1;} total+=len; if(total>cap) bad("output too large"); }
        return buf[pos++];
    }
    // returns 0 on EOF, 1 on token, fills tok (NUL terminated, max 63 chars); too-long tokens => invalid
    int token(char* tok){
        int c=get();
        while(c==' '||c=='\n'||c=='\r'||c=='\t'||c=='\v'||c=='\f') c=get();
        if(c<0) return 0;
        int n=0;
        while(c>=0 && !(c==' '||c=='\n'||c=='\r'||c=='\t'||c=='\v'||c=='\f')){
            if(n>=62) bad("token too long");
            tok[n++]=(char)c; c=get();
        }
        tok[n]=0; return 1;
    }
};
// strict integer: optional '-', digits only, <= 18 digits
static bool parseInt(const char* s, ll& out){
    bool neg=false; if(*s=='-'){neg=true;s++;}
    if(!*s) return false;
    size_t n=strlen(s); if(n>18) return false;
    ll v=0; for(;*s;s++){ if(*s<'0'||*s>'9') return false; v=v*10+(*s-'0'); }
    out=neg?-v:v; return true;
}

int main(int argc,char**argv){
    if(argc<4){ printf("usage\nPOINTS 0\n"); return 0; }
    // ---- input ----
    FILE* fi=fopen(argv[1],"r"); if(!fi){ bad("cannot open input"); }
    int N=0,M=0;
    if(fscanf(fi,"%d",&N)!=1||N<1) bad("bad input");
    vector<int> S(N);
    for(int i=0;i<N;i++) if(fscanf(fi,"%d",&S[i])!=1) bad("bad input");
    if(fscanf(fi,"%d",&M)!=1) bad("bad input");
    vector<int> X(M),Y(M);
    for(int i=0;i<M;i++) if(fscanf(fi,"%d %d",&X[i],&Y[i])!=2) bad("bad input");
    fclose(fi);
    // ---- ref ----
    ll B=-1,H=-1;
    { FILE* fr=fopen(argv[3],"r"); if(fr){ long long b,h; if(fscanf(fr,"%lld %lld",&b,&h)==2){B=b;H=h;} fclose(fr);} }
    // ---- contestant output ----
    FILE* fo=fopen(argv[2],"rb"); if(!fo) bad("cannot open output");
    Reader rd(fo, (size_t)96<<20);
    char tok[64]; ll R;
    if(!rd.token(tok)) bad("empty output");
    if(!parseInt(tok,R)) bad("R not an integer");
    if(R<0||R>M) bad("R out of range");
    vector<int> U(R),Vv(R);
    for(ll k=0;k<R;k++){
        ll u,v;
        if(!rd.token(tok)) bad("truncated output (swaps)");
        if(!parseInt(tok,u)) bad("bad u");
        if(!rd.token(tok)) bad("truncated output (swaps)");
        if(!parseInt(tok,v)) bad("bad v");
        if(u<0||u>=N||v<0||v>=N) bad("index out of range");
        U[k]=(int)u; Vv[k]=(int)v;
    }
    ll Vclaim;
    if(!rd.token(tok)) bad("missing V");
    if(!parseInt(tok,Vclaim)) bad("V not an integer");
    if(rd.token(tok)) bad("extra tokens after V");
    // ---- simulate ----
    ll sumd=0;
    for(ll k=0;k<R;k++){
        swap(S[X[k]],S[Y[k]]);
        swap(S[U[k]],S[Vv[k]]);
        sumd+=llabs((ll)U[k]-Vv[k]);
    }
    for(int i=0;i<N;i++) if(S[i]!=i) bad("array not sorted after R rounds");
    lll Vc=(lll)R*sumd;
    if(Vc!=(lll)Vclaim) bad("claimed V differs from recomputed V");
    ll V=(ll)Vc;
    char msg[256];
    if(V==0) finish(100,"V=0");
    if(B<0||H<0) bad("no/invalid reference file");
    long double Vd=V, Bd=B, Hd=H, P;
    if(Bd>Hd){
        long double L=60.0L*max((long double)0,(Bd-Vd)/(Bd-Hd));
        if(L<=60.0L) P=L;
        else P=min((long double)100, 60.0L+logl(Hd/Vd));
    } else {
        // degenerate reference (B<=H): 60*H/V below target, log band above
        if(Vd<=Hd && Hd>0) P=min((long double)100, 60.0L+logl(Hd/Vd));
        else P=60.0L*Hd/Vd;
    }
    snprintf(msg,sizeof msg,"V=%lld B=%lld H=%lld R=%lld",V,B,H,R);
    finish((double)P,msg);
}
