// Checker for problem 23 (A=B: write an A=B program deciding "is t a substring of s" for inputs sSt).
// Usage: check <in> <out> <ref>.  <in> holds Tid; the checker derives its test strings from Tid.
// See DECISIONS.md (problem 23) for the generator and the scoring rules.
// Fast A=B interpreter. Program lines: string1=string2 or string1=(return)string2 (|string|<=3).
// Fast A=B interpreter. Program lines: string1=string2 or string1=(return)string2 (|string|<=3).
#include <bits/stdc++.h>
#if defined(__SSE2__)
#include <emmintrin.h>
#endif
using namespace std;

struct ABProg {
    struct Line { string a,b; bool ret; };
    vector<Line> lines;
    // distinct patterns (only the first line using a pattern can ever fire)
    vector<int> patLine;        // pattern id -> line index (first line having it)
    vector<int> lineOfPat;      // pattern id -> line index
    vector<int> lineToPat;      // line -> pattern id or -1 (if shadowed by an earlier identical pattern)
    vector<int> table;          // code -> pattern id (or -1)
    int emptyLine=-1;           // first line with empty string1 (always fires; lines after it are dead)
    static int cc(char c){      // char code 1..62, 0 invalid
        if(c>='a'&&c<='z') return 1+(c-'a');
        if(c>='A'&&c<='Z') return 27+(c-'A');
        if(c>='0'&&c<='9') return 53+(c-'0');
        return 0;
    }
    static int code(const char* p,int len){ int v=0, m=1; for(int i=0;i<len;i++){ v+=cc(p[i])*m; m*=64; } return v; }
    void build(){
        table.assign(1<<18,-1);
        lineToPat.assign(lines.size(),-1);
        patLine.clear();
        for(size_t i=0;i<lines.size();i++){
            const string& a=lines[i].a;
            if(a.empty()){ if(emptyLine<0) emptyLine=(int)i; break; } // lines after an empty-pattern line are unreachable
            int c=code(a.data(),(int)a.size())+ (int)0;
            // encode length in code: codes of different length differ since chars are nonzero (1..62) and 0 pads
            if(table[c]<0){ table[c]=(int)patLine.size(); patLine.push_back((int)i); lineToPat[i]=table[c]; }
        }
    }
};

// leftmost index i (i+al<=len) with s[i..i+al)==a[0..al), or -1. Buffer s must have >=32 readable bytes after len.
static inline long abFind(const char* s,size_t len,const char* a,size_t al){
    if(al>len) return -1;
    if(al==1){ const char* q=(const char*)memchr(s,a[0],len); return q? (long)(q-s) : -1; }
    size_t last=len-al; // last valid start index
    size_t i=0;
#if defined(__SSE2__)
    __m128i c0=_mm_set1_epi8(a[0]), c1=_mm_set1_epi8(a[1]), c2=_mm_set1_epi8(al>=3?a[2]:0);
    for(;i<=last;i+=16){
        __m128i v0=_mm_loadu_si128((const __m128i*)(s+i));
        __m128i v1=_mm_loadu_si128((const __m128i*)(s+i+1));
        __m128i m=_mm_and_si128(_mm_cmpeq_epi8(v0,c0),_mm_cmpeq_epi8(v1,c1));
        if(al>=3){ __m128i v2=_mm_loadu_si128((const __m128i*)(s+i+2)); m=_mm_and_si128(m,_mm_cmpeq_epi8(v2,c2)); }
        unsigned mask=(unsigned)_mm_movemask_epi8(m);
        if(mask){
            size_t rem=last-i+1; if(rem<16) mask&=(1u<<rem)-1;
            if(mask) return (long)(i+__builtin_ctz(mask));
        }
    }
    return -1;
#else
    for(;i<=last;i++){ if(s[i]==a[0]&&s[i+1]==a[1]&&(al<3||s[i+2]==a[2])) return (long)i; }
    return -1;
#endif
}

// Result of running on one input.
struct ABResult { int status; /*0 ok,1 steps exceeded,2 length exceeded*/ string out; long long steps; };

static ABResult abRun(const ABProg& P, const string& input, long long maxSteps, size_t maxLen){
    int np=(int)P.patLine.size();
    int nl=(int)P.lines.size();
    vector<int> cnt(np,0);
    int words=(nl+63)/64;
    vector<unsigned long long> active(words+1,0);
    static thread_local vector<char> buf; // string storage with slack
    size_t cap=maxLen+16;
    buf.assign(cap+64,0);
    char* s=buf.data(); size_t len=input.size();
    if(len>maxLen) return {2,"",0};
    memcpy(s,input.data(),len);
    auto setActive=[&](int line,bool on){ if(on) active[line>>6]|=1ULL<<(line&63); else active[line>>6]&=~(1ULL<<(line&63)); };
    auto winAdd=[&](size_t st,int ln,int delta){
        int c=ABProg::code(s+st,ln); int pid=P.table[c]; if(pid<0) return;
        int before=cnt[pid]; cnt[pid]+=delta;
        if(before==0 && cnt[pid]>0) setActive(P.patLine[pid],true);
        else if(before>0 && cnt[pid]==0) setActive(P.patLine[pid],false);
    };
    // initial counts
    for(size_t i=0;i<len;i++) for(int ln=1;ln<=3 && i+ln<=len;ln++) winAdd(i,ln,1);
    long long steps=0;
    int emptyLine=P.emptyLine;
    while(true){
        // find first active line
        int line=-1;
        for(int w=0;w<words;w++) if(active[w]){ line=w*64+__builtin_ctzll(active[w]); break; }
        if(emptyLine>=0 && (line<0 || line>emptyLine)) line=emptyLine;
        if(line<0) return {0,string(s,len),steps};
        steps++;
        if(steps>maxSteps) return {1,"",steps};
        const ABProg::Line& L=P.lines[line];
        if(L.ret) return {0,L.b,steps};
        const string& a=L.a; const string& b=L.b;
        size_t pos=0;
        if(!a.empty()){
            // leftmost occurrence
            long f=abFind(s,len,a.data(),a.size());
            if(f<0) return {0,"",-1}; // internal inconsistency, should not happen
            pos=(size_t)f;
        }
        size_t al=a.size(), bl=b.size();
        if(len-al+bl>maxLen) return {2,"",steps};
        // remove old affected windows
        auto affected=[&](bool add,size_t regionLen){
            // windows [st,st+ln) with st<pos+regionLen and st+ln>pos, within current string
            size_t lo = pos>=2? pos-2:0;
            size_t hi = pos+regionLen; // exclusive upper bound for st (st<hi), but if regionLen==0 st<pos
            for(size_t st=lo; st<hi && st<len; st++)
                for(int ln=1;ln<=3 && st+ln<=len;ln++){
                    if(st+ln>pos) winAdd(st,ln,add?1:-1);
                }
        };
        affected(false,al);
        // edit
        if(bl!=al){ memmove(s+pos+bl,s+pos+al,len-pos-al); len=len-al+bl; }
        memcpy(s+pos,b.data(),bl);
        affected(true,bl);
    }
}

static void finish(double p, const char* msg){
    if(!(p>=0)) p=0; if(p>100) p=100;
    if(msg && *msg) printf("%s\n", msg);
    printf("POINTS %.9f\n", p);
    exit(0);
}

typedef unsigned long long u64;
struct RNG{
    u64 s;
    explicit RNG(u64 seed):s(seed){ next(); next(); }
    u64 next(){ s+=0x9e3779b97f4a7c15ULL; u64 z=s; z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL; z=(z^(z>>27))*0x94d049bb133111ebULL; return z^(z>>31); }
    int range(int lo,int hi){ if(hi<=lo) return lo; return lo+(int)(next()%(u64)(hi-lo+1)); }
    bool coin(int num,int den){ return (int)(next()%den)<num; }
};

struct Case{ string s,t; bool scored; };

static string randStr(RNG& r,int len,const string& alpha){
    string x; for(int i=0;i<len;i++) x.push_back(alpha[r.range(0,(int)alpha.size()-1)]); return x;
}
static string pickAlpha(RNG& r){
    int k=r.range(1,3); string a="abc";
    // random subset of size k
    for(int i=2;i>0;i--) swap(a[i],a[r.range(0,i)]);
    return a.substr(0,k);
}

// Build one case of total length L=|s|+|t|+1. If full==false, |t|<=|s| always.
static Case makeCase(RNG& r,int L,bool full,bool scored){
    int fam=r.range(0,full?9:8);
    string alpha=pickAlpha(r);
    int n=L-1; // |s|+|t|
    int lt;
    int ch=r.range(0,5);
    if(ch==0) lt=1; else if(ch==1) lt=min(2,n-1); else if(ch==2) lt=n/2; else if(ch==3) lt=r.range(1,max(1,n/2)); else if(ch==4) lt=r.range(1,max(1,n/4)); else lt=max(1,n/2-r.range(0,2));
    if(lt<1) lt=1; if(lt>n-1) lt=n-1;
    if(!full && lt>n-lt) lt=n-lt; // ensure |t|<=|s|
    if(lt<1) lt=1;
    int ls=n-lt;
    string s,t;
    auto sub=[&](const string& x,int len){ if(len>(int)x.size()) len=x.size(); int i=r.range(0,(int)x.size()-len); return x.substr(i,len); };
    switch(fam){
    case 0: s=randStr(r,ls,alpha); t=randStr(r,lt,alpha); break;
    case 1: s=randStr(r,ls,alpha); t=sub(s,lt); break;
    case 2: { s=randStr(r,ls,alpha); t=sub(s,lt); int p=r.range(0,(int)t.size()-1); t[p]="abc"[r.range(0,2)]; break; }
    case 3: { // periodic
        int per=r.range(1,3); string base=randStr(r,per,"abc"); s.clear(); while((int)s.size()<ls) s+=base; s.resize(ls);
        int sh=r.range(0,per); t.clear(); string b2=base; rotate(b2.begin(),b2.begin()+(sh%per),b2.end()); while((int)t.size()<lt) t+=b2; t.resize(lt);
        if(r.coin(1,3)) t.back()=(t.back()=='a')?'b':'a';
        break; }
    case 4: { // KMP killer: a^k b ... vs a^m b
        int k=r.range(0,max(0,ls-1)); s=string(k,'a')+string(ls-k,'b'); if(r.coin(1,2)) s=string(ls-1,'a')+'b';
        int m=r.range(0,lt-1); t=string(m,'a')+string(lt-m,'b'); if(r.coin(1,3)) { t=string(lt,'a'); if(lt>1&&r.coin(1,2)) t.back()='b'; }
        break; }
    case 5: // prefix / suffix of s
        s=randStr(r,ls,alpha); t=r.coin(1,2)? s.substr(0,min(lt,ls)) : s.substr(ls-min(lt,ls)); break;
    case 6: { // unary s, various t
        s=string(ls,'a'); t=string(lt,'a'); if(r.coin(1,2)) t[r.range(0,lt-1)]='b'; break; }
    case 7: { // t equal to s or s shifted by one (when sizes fit), else substring with last char changed
        s=randStr(r,ls,alpha); t=sub(s,lt); t.back()=(t.back()=='a')?'b':'a'; if(r.coin(1,2)) t=s.substr(0,min(lt,ls)); break; }
    case 8: { // t contains/starts with unusual mix, alphabet {a,b,c}
        s=randStr(r,ls,"abc"); t=sub(s,lt); if(r.coin(1,2)) { int p=r.range(0,(int)t.size()-1); t.insert(t.begin()+p,'c'); t.pop_back(); } break; }
    default: { // full only: t longer than s (|t|>|s|)
        int lt2=max(n/2+1, n-r.range(1,max(1,n/2))); if(lt2>n-1) lt2=n-1; if(lt2<1) lt2=1; int ls2=n-lt2;
        s=randStr(r,ls2,alpha); t=randStr(r,lt2,alpha);
        if(r.coin(1,2) && ls2<=lt2){ int p=r.range(0,lt2-ls2); t=t.substr(0,p)+s+t.substr(p+ls2); t.resize(lt2); }
        break; }
    }
    // fix sizes (the families may produce slightly different sizes): rebuild to exactly L if necessary
    if((int)s.size()+(int)t.size()+1!=L){
        s=randStr(r,max(1,ls),alpha); t=randStr(r,max(1,n-(int)s.size()),alpha);
        if((int)s.size()+(int)t.size()+1!=L){ s=string(max(1,L-2),'a'); t="a"; }
    }
    if(s.empty()) s="a"; if(t.empty()) t="a";
    return {s,t,scored};
}

int main(int argc, char** argv){
    if(argc<3) finish(0,"usage");
    long long Tid=0;
    { FILE* fi=fopen(argv[1],"rb"); if(fi){ if(fscanf(fi,"%lld",&Tid)!=1) Tid=0; fclose(fi);} }
    if(Tid<0) Tid=-Tid;
    // ---------- parse the contestant's program ----------
    FILE* fo=fopen(argv[2],"rb"); if(!fo) finish(0,"cannot open output");
    string data; { char buf[1<<16]; size_t rr; while((rr=fread(buf,1,sizeof buf,fo))>0){ data.append(buf,rr); if(data.size()>(1<<22)) finish(0,"program too large"); } fclose(fo); }
    ABProg prog;
    { size_t pos=0; while(pos<=data.size()){
        size_t e=data.find('\n',pos); string ln= (e==string::npos)? data.substr(pos): data.substr(pos,e-pos);
        pos = (e==string::npos)? data.size()+1 : e+1;
        if(!ln.empty() && ln.back()=='\r') ln.pop_back();
        if(ln.empty()) continue;
        size_t eq=ln.find('=');
        if(eq==string::npos) finish(0,"instruction without '='");
        if(ln.find('=',eq+1)!=string::npos) finish(0,"instruction with more than one '='");
        ABProg::Line L; L.a=ln.substr(0,eq); string rhs=ln.substr(eq+1); L.ret=false;
        if(rhs.compare(0,8,"(return)")==0){ L.ret=true; rhs=rhs.substr(8); }
        L.b=rhs;
        auto okStr=[&](const string& x){ if(x.size()>3) return false; for(char c:x) if(ABProg::cc(c)==0) return false; return true; };
        if(!okStr(L.a)||!okStr(L.b)) finish(0,"invalid string in instruction (length>3 or character not allowed)");
        prog.lines.push_back(L);
        if(prog.lines.size()>1000) finish(0,"more than 1000 instructions");
    } }
    prog.build();

    // ---------- test strings ----------
    int idx=(int)(Tid%100);
    bool full = !(idx>=1 && idx<=16) || idx==3||idx==4||idx==7||idx==8||idx==9||idx==10;
    RNG rng((u64)Tid*0x2545F4914F6CDD1DULL+12345);
    vector<Case> cases;
    // exhaustive tiny strings (correctness only)
    for(int ls=1;ls<=2;ls++) for(int lt=1;lt<=2;lt++){
        if(!full && lt>ls) continue;
        int ns=ls==1?3:9, nt=lt==1?3:9;
        for(int a=0;a<ns;a++) for(int b=0;b<nt;b++){
            string s,t; int x=a; for(int i=0;i<ls;i++){ s.push_back("abc"[x%3]); x/=3; } x=b; for(int i=0;i<lt;i++){ t.push_back("abc"[x%3]); x/=3; }
            cases.push_back({s,t,true});
        }
    }
    for(int i=0;i<60;i++) cases.push_back(makeCase(rng,rng.range(3,14),full,true));
    for(int i=0;i<40;i++) cases.push_back(makeCase(rng,rng.range(15,60),full,true));
    const int SL[12]={3,5,8,12,20,35,60,100,200,400,700,1000};
    for(int i=0;i<12;i++) cases.push_back(makeCase(rng,SL[i],full,true));
#ifdef DUMPCASES
    for(auto& c:cases) printf("%s %s\n",c.s.c_str(),c.t.c_str());
    return 0;
#endif
    // ---------- run ----------
    double sum=0; int ns=0;
    for(size_t ci=0;ci<cases.size();ci++){
        const Case& c=cases[ci];
        string in=c.s+"S"+c.t;
        long long l=(long long)in.size();
        long long C=max(2*l*l,50LL);
        ABResult r=abRun(prog,in,2*C,(size_t)(2*(2*l+10)));
        if(r.status==1) { char m[200]; snprintf(m,sizeof m,"instruction limit exceeded on a string of length %lld",l); finish(0,m); }
        if(r.status==2) { char m[200]; snprintf(m,sizeof m,"string length limit exceeded on a string of length %lld",l); finish(0,m); }
        string expect = (c.s.find(c.t)!=string::npos)?"1":"0";
        if(r.out!=expect){ char m[300]; snprintf(m,sizeof m,"wrong answer on a string of length %lld",l); finish(0,m); }
        if(c.scored){
            double x=(double)r.steps, Cd=(double)C, P;
            double L=60*max(0.0,(2*Cd-x)/Cd);
            if(x<=0) P=100; else if(L<=60) P=L; else P=min(100.0,60+log(Cd/x));
            sum+=P; ns++;
        }
    }
    finish(ns?sum/ns:0,"ok");
}
