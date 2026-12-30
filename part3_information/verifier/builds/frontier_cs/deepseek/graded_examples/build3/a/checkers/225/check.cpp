#include <bits/stdc++.h>
using namespace std;
static inline uint64_t splitmix64(uint64_t x){
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    ifstream fin(argv[1]); if(!fin){printf("POINTS 0\n");return 0;}
    long long n,q; if(!(fin>>n>>q)){printf("POINTS 0\n");return 0;}
    if(n<1||n>4096||q<1||q>65536){printf("POINTS 0\n");return 0;}
    vector<int> a(n);
    for(long long i=0;i<n;i++) if(!(fin>>a[i])){printf("POINTS 0\n");return 0;}
    vector<pair<int,int>> queries(q);
    for(long long i=0;i<q;i++){
        long long l,r; if(!(fin>>l>>r)){printf("POINTS 0\n");return 0;}
        if(l<1||r>n||l>r){printf("POINTS 0\n");return 0;}
        queries[i]={(int)l,(int)r};
    }
    // prefix hashes
    vector<uint64_t> pre1(n+1,0), pre2(n+1,0);
    for(long long i=0;i<n;i++){
        uint64_t v=(uint64_t)a[i];
        pre1[i+1]=pre1[i]^splitmix64(v);
        pre2[i+1]=pre2[i]+splitmix64(v+1234567ULL);
    }
    // read output fully
    ifstream fout(argv[2],ios::binary);
    string data; {
        const size_t CAP=100ull*1024*1024;
        char buf[65536];
        while(fout && data.size()<CAP){
            fout.read(buf,sizeof(buf)); streamsize got=fout.gcount(); if(got<=0)break;
            data.append(buf,(size_t)got);
            if(data.size()>CAP){printf("POINTS 0\n");return 0;}
        }
    }
    const char* ptr=data.c_str(); const char* endp=ptr+data.size();
    auto nextInt=[&](long long &v)->bool{
        while(ptr<endp && isspace((unsigned char)*ptr)) ptr++;
        if(ptr>=endp) return false;
        bool neg=false; if(*ptr=='-'){neg=true;ptr++;}
        if(ptr>=endp || !isdigit((unsigned char)*ptr)) return false;
        long long x=0;
        while(ptr<endp && isdigit((unsigned char)*ptr)){
            if(x> (1LL<<60)) return false;
            x=x*10+(*ptr-'0'); ptr++;
        }
        v=neg?-x:x; return true;
    };
    long long cnt; if(!nextInt(cnt)){printf("POINTS 0\n");return 0;}
    if(cnt<n || cnt>2200000LL){printf("POINTS 0\n");return 0;}
    long long mcnt=cnt-n;
    size_t CNT=(size_t)cnt+1;
    vector<int> sz(CNT), mn(CNT), mx(CNT);
    vector<uint64_t> h1(CNT), h2(CNT);
    for(long long i=0;i<n;i++){
        size_t e=(size_t)i+1; int v=a[i];
        sz[e]=1; mn[e]=mx[e]=v;
        h1[e]=splitmix64((uint64_t)v);
        h2[e]=splitmix64((uint64_t)v+1234567ULL);
    }
    long long cur=n;
    for(long long op=0; op<mcnt; op++){
        long long u,v; if(!nextInt(u)||!nextInt(v)){printf("POINTS 0\n");return 0;}
        if(u<1||u>cur||v<1||v>cur){printf("POINTS 0\n");return 0;}
        if(!(mx[u]<mn[v])){printf("POINTS 0\n");return 0;}
        cur++;
        size_t U=(size_t)u,V=(size_t)v,E=(size_t)cur;
        sz[E]=sz[U]+sz[V];
        mn[E]=mn[U];
        mx[E]=mx[V];
        h1[E]=h1[U]^h1[V];
        h2[E]=h2[U]+h2[V];
    }
    if(cur!=cnt){printf("POINTS 0\n");return 0;}
    for(long long i=0;i<q;i++){
        long long kid; if(!nextInt(kid)){printf("POINTS 0\n");return 0;}
        if(kid<1||kid>cnt){printf("POINTS 0\n");return 0;}
        int l=queries[i].first, r=queries[i].second;
        size_t K=(size_t)kid;
        if(sz[K] != r-l+1){printf("POINTS 0\n");return 0;}
        uint64_t want1=pre1[r]^pre1[l-1];
        uint64_t want2=pre2[r]-pre2[l-1];
        if(h1[K]!=want1 || h2[K]!=want2){printf("POINTS 0\n");return 0;}
    }
    double C=(double)cnt;
    double P;
    if(C>=880000.0){
        P=100.0*(1.0-C/2200000.0);
        P=max(0.0,P);
    } else {
        double r=880000.0/C;
        P=min(100.0,60.0+log(r));
    }
    if(!isfinite(P))P=0;
    P=max(0.0,min(100.0,P));
    printf("POINTS %.10f\n",P);
    return 0;
}
