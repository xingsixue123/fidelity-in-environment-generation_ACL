// Checker for problem 145 (Number Loop construction). Usage: check <in> <out> <ref>
// Counts the exact number of valid loops (capped at 6) with a frontier (plug) DP.
// Exact (capped) counter of Slitherlink solutions via vertex-based plug DP.
// R x C cells, clue[i][j] in {-1,0,1,2,3}; returns min(count, cap) of single non-empty loops.
// Exact (capped) counter of Slitherlink solutions via vertex-based plug DP.
// R x C cells, clue[i][j] in {-1,0,1,2,3}; returns min(count, cap) of single non-empty loops.
#include <bits/stdc++.h>
using namespace std;
typedef unsigned long long u64;

struct HT {
    static constexpr u64 EMPTY=~0ULL;
    vector<u64> keys; vector<unsigned char> vals; size_t cap=0, n=0;
    void init(size_t c){ cap=16; while(cap<c*2) cap<<=1; keys.assign(cap,EMPTY); vals.assign(cap,0); n=0; }
    void release(){ vector<u64>().swap(keys); vector<unsigned char>().swap(vals); cap=0; n=0; }
    static inline u64 hsh(u64 x){ x^=x>>33; x*=0xff51afd7ed558ccdULL; x^=x>>33; x*=0xc4ceb9fe1a85ec53ULL; x^=x>>33; return x; }
    void add(u64 k,int v,int capv){
        if((n+1)*2>cap) grow();
        size_t m=cap-1, p=hsh(k)&m;
        while(keys[p]!=EMPTY){ if(keys[p]==k){ vals[p]=(unsigned char)min(capv,(int)vals[p]+v); return; } p=(p+1)&m; }
        keys[p]=k; vals[p]=(unsigned char)min(capv,v); n++;
    }
    void grow(){
        vector<u64> ok; vector<unsigned char> ov; ok.swap(keys); ov.swap(vals);
        size_t oc=cap; cap<<=1; keys.assign(cap,EMPTY); vals.assign(cap,0); n=0;
        size_t m=cap-1;
        for(size_t i=0;i<oc;i++) if(ok[i]!=EMPTY){ size_t p=hsh(ok[i])&m; while(keys[p]!=EMPTY) p=(p+1)&m; keys[p]=ok[i]; vals[p]=ov[i]; n++; }
    }
};

static int slitherCount(int R,int C,const vector<vector<int>>& clue,int capv, size_t* maxStates=nullptr){
    const int NP=C+2;                 // plug positions
    const u64 PM=(1ULL<<(2*NP))-1;    // plug mask
    const int BOFF=2*NP;              // B bits offset (C bits)
    const int FOFF=BOFF+C;            // closed flag
    HT cur, nxt; cur.init(16);
    cur.add(0,1,capv);
    auto plug=[&](u64 s,int p)->int{ return (int)((s>>(2*p))&3); };
    auto setp=[&](u64 s,int p,int v)->u64{ return (s&~(3ULL<<(2*p)))|((u64)v<<(2*p)); };
    for(int i=0;i<=R;i++){
        for(int j=0;j<=C;j++){
            nxt.init(max<size_t>(16,cur.n));
            if(maxStates) *maxStates=max(*maxStates,cur.n);
            for(size_t idx=0;idx<cur.cap;idx++){
                if(cur.keys[idx]==HT::EMPTY) continue;
                u64 s=cur.keys[idx]; int cnt=cur.vals[idx];
                int L=plug(s,j), U=plug(s,j+1);
                bool closed=(s>>FOFF)&1;
                for(int dn=0;dn<=(i<R?1:0);dn++) for(int rt=0;rt<=(j<C?1:0);rt++){
                    int deg=(L!=0)+(U!=0)+dn+rt;
                    if(deg!=0&&deg!=2) continue;
                    if(closed && (dn||rt)) continue;
                    // (a) bottom of cell (i-1,j)
                    if(i>=1 && j<C && clue[i-1][j]>=0){ int b=(s>>(BOFF+j))&1; if(b!=rt) continue; }
                    u64 ns=s;
                    // (b) cell (i,j-1)
                    if(i<R && j>=1){
                        int d=clue[i][j-1];
                        int nb=0;
                        if(d>=0){
                            int need=d-(L!=0)-(plug(s,j-1)!=0)-dn;
                            if(need<0||need>1) continue;
                            nb=need;
                        }
                        ns=(ns&~(1ULL<<(BOFF+j-1)))|((u64)nb<<(BOFF+j-1));
                    }
                    // also clear B[j] consumed? (B[j] gets overwritten at next vertex, but for clue-less cells keep 0)
                    if(i>=1 && j<C) ns&=~(1ULL<<(BOFF+j));
                    // plug transitions
                    if(L && U){
                        if(L==1&&U==2){
                            // closing a loop: all other plugs must be zero
                            u64 pl=s&PM; pl=setp(pl,j,0); pl=setp(pl,j+1,0);
                            if(pl!=0) continue;
                            ns=(ns&~PM)|(1ULL<<FOFF);
                        } else if(L==2&&U==1){
                            ns=setp(setp(ns,j,0),j+1,0);
                        } else if(L==1&&U==1){
                            int depth=0, q=j+2;
                            for(;q<NP;q++){ int v=plug(ns,q); if(v==1) depth++; else if(v==2){ if(depth==0) break; depth--; } }
                            if(q>=NP) continue; // should not happen
                            ns=setp(ns,q,1);
                            ns=setp(setp(ns,j,0),j+1,0);
                        } else { // 2,2
                            int depth=0, q=j-1;
                            for(;q>=0;q--){ int v=plug(ns,q); if(v==2) depth++; else if(v==1){ if(depth==0) break; depth--; } }
                            if(q<0) continue;
                            ns=setp(ns,q,2);
                            ns=setp(setp(ns,j,0),j+1,0);
                        }
                    } else if(L||U){
                        int v=L?L:U;
                        ns=setp(setp(ns,j,dn?v:0),j+1,rt?v:0);
                    } else {
                        if(dn&&rt){ ns=setp(setp(ns,j,1),j+1,2); }
                        else ns=setp(setp(ns,j,0),j+1,0);
                    }
                    if(j==C){ // new row: shift plugs
                        u64 pl=(ns&PM)<<2; pl&=PM;
                        ns=(ns&~PM)|pl;
                    }
                    nxt.add(ns,cnt,capv);
                }
            }
            swap(cur,nxt); nxt.release();
            if(cur.n==0) return 0;
        }
    }
    int total=0;
    for(size_t idx=0;idx<cur.cap;idx++){
        if(cur.keys[idx]==HT::EMPTY) continue;
        u64 s=cur.keys[idx];
        if(((s>>FOFF)&1) && (s&PM)==0) total=min(capv,total+cur.vals[idx]);
    }
    return total;
}

static void finish(double p, const char* msg){
    if(p<0) p=0; if(p>100) p=100;
    if(msg && *msg) printf("%s\n", msg);
    printf("POINTS %.9f\n", p);
    exit(0);
}

static const char* TEMPLATE[12]={
"?   ?   ??? ",
"?? ??  ?   ?",
"? ? ?  ?   ?",
"? ? ?  ???? ",
"? ? ?  ?    ",
"?   ?  ?    ",
"            ",
"?  ?   ?????",
"? ?      ?  ",
"??   ? ? ?  ",
"? ?  ? ? ?  ",
"?  ? ??? ?  "};

int main(int argc, char** argv){
    if(argc<3) finish(0,"usage");
    int mode=0;
    { FILE* fi=fopen(argv[1],"rb"); if(!fi) finish(0,"cannot open input"); if(fscanf(fi,"%d",&mode)!=1) mode=0; fclose(fi); }
    // read output (bounded)
    FILE* fo=fopen(argv[2],"rb"); if(!fo) finish(0,"cannot open output");
    string data; { char buf[4096]; size_t r; while((r=fread(buf,1,sizeof buf,fo))>0){ data.append(buf,r); if(data.size()>(1<<20)) finish(0,"output too large"); } fclose(fo); }
    while(!data.empty() && (data.back()=='\n'||data.back()=='\r')) data.pop_back();
    vector<string> lines; { string cur; for(char ch:data){ if(ch=='\n'){ lines.push_back(cur); cur.clear(); } else cur.push_back(ch); } lines.push_back(cur); }
    for(auto& l:lines) if(!l.empty() && l.back()=='\r') l.pop_back();
    if(lines.size()!=12) finish(0,"output must have exactly 12 lines");
    vector<vector<int>> clue(12, vector<int>(12,-1));
    int lo=(mode==1)?1:0, ones=0, nclue=0;
    for(int i=0;i<12;i++){
        if(lines[i].size()!=12) finish(0,"each line must have exactly 12 characters");
        for(int j=0;j<12;j++){
            char t=TEMPLATE[i][j], c=lines[i][j];
            if(t==' '){ if(c!=' ') finish(0,"blank position of the template changed"); }
            else{
                if(c<'0'||c>'3') finish(0,"clue cell must hold a digit 0..3");
                int d=c-'0'; if(d<lo) finish(0,"digit not allowed in this mode");
                clue[i][j]=d; nclue++; if(d==1) ones++;
            }
        }
    }
    if(nclue!=56) finish(0,"internal: template clue count");
    int c=slitherCount(12,12,clue,6);
    double u=ones/56.0, P;
    if(c==0) P=0;
    else if(c>=6) P=1+9*u;
    else if(c==5) P=10+10*u;
    else if(c==4) P=20+10*u;
    else if(c==3) P=30+10*u;
    else if(c==2) P=40+10*u;
    else{
        double Lp=50+50*u;
        double E=56*(1-u);
        if(ones==56) P=100;
        else if(Lp<=60) P=Lp;
        else P=min(100.0, 60+log(44.8/E));
    }
    char msg[64]; snprintf(msg,sizeof msg,"solutions=%d ones=%d",c,ones);
    finish(P,msg);
}
