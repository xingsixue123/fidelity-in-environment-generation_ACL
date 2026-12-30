#include <bits/stdc++.h>
#include <fcntl.h>
#include <unistd.h>
using namespace std;
struct Scan {
    static const int SZ=1<<22; int fd; vector<char> buf; int len=0,pos=0;
    Scan(const char* path): buf(SZ) { fd=open(path,O_RDONLY); }
    ~Scan(){ if(fd>=0) close(fd); }
    int gc(){ if(pos>=len){ len=read(fd,buf.data(),SZ); pos=0; if(len<=0) return -1; } return buf[pos++]; }
    bool nextInt(long long &x){
        int ch=gc(); while(ch>=0 && (ch==' '||ch=='\n'||ch=='\r'||ch=='\t')) ch=gc();
        if(ch<0) return false;
        bool neg=false; if(ch=='-'){ neg=true; ch=gc(); }
        if(ch<'0'||ch>'9') return false;
        unsigned long long v=0; int nd=0; while(ch>='0'&&ch<='9'){ if(++nd>18) return false; v=v*10+(ch-'0'); ch=gc(); }
        x=neg?-(long long)v:(long long)v; return true;
    }
};
static inline uint64_t splitmix64(uint64_t x){ x+=0x9e3779b97f4a7c15ULL; x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL; x=(x^(x>>27))*0x94d049bb133111ebULL; return x^(x>>31); }
int main(int argc,char**argv){
    if(argc<4){ puts("POINTS 0"); return 0; }
    Scan in(argv[1]);
    long long n,q;
    if(!in.nextInt(n)||!in.nextInt(q)||n<1||n>4096||q<1||q>65536){ puts("POINTS 0"); return 0; }
    vector<int> a(n+1);
    for(int i=1;i<=n;i++){ long long v; if(!in.nextInt(v)||v<1||v>n){puts("POINTS 0");return 0;} a[i]=(int)v; }
    { vector<char> seen(n+1,0); for(int i=1;i<=n;i++){ if(seen[a[i]]){puts("POINTS 0");return 0;} seen[a[i]]=1; } }
    vector<int> L(q),R(q);
    for(int i=0;i<q;i++){ long long l,r; if(!in.nextInt(l)||!in.nextInt(r)||l<1||r>n||l>r){puts("POINTS 0");return 0;} L[i]=(int)l; R[i]=(int)r; }
    vector<uint64_t> p1(n+1,0),p2(n+1,0);
    for(int i=1;i<=n;i++){ uint64_t v=(uint64_t)a[i]; p1[i]=p1[i-1]^splitmix64(v+0x123456789abcdefULL); p2[i]=p2[i-1]^splitmix64(v*0x9e3779b97f4a7c15ULL+0xabcdef123456789ULL); }
    Scan out(argv[2]);
    long long cntE; if(!out.nextInt(cntE)||cntE<n||cntE>2200000){ puts("POINTS 0"); return 0; }
    vector<int> lo((size_t)cntE+1), hi((size_t)cntE+1), ccnt((size_t)cntE+1);
    vector<uint64_t> h1((size_t)cntE+1), h2((size_t)cntE+1);
    for(int i=1;i<=n;i++){ int v=a[i]; lo[i]=hi[i]=v; ccnt[i]=1; h1[i]=splitmix64((uint64_t)v+0x123456789abcdefULL); h2[i]=splitmix64((uint64_t)v*0x9e3779b97f4a7c15ULL+0xabcdef123456789ULL); }
    for(long long t=n+1;t<=cntE;t++){
        long long u,v; if(!out.nextInt(u)||!out.nextInt(v)){ puts("POINTS 0"); return 0; }
        if(u<1||u>t-1||v<1||v>t-1){ puts("POINTS 0"); return 0; }
        if(!(hi[u] < lo[v])){ puts("POINTS 0"); return 0; }
        lo[t]=lo[u]; hi[t]=hi[v]; ccnt[t]=ccnt[u]+ccnt[v]; h1[t]=h1[u]^h1[v]; h2[t]=h2[u]^h2[v];
    }
    for(int i=0;i<q;i++){
        long long k; if(!out.nextInt(k)||k<1||k>cntE){ puts("POINTS 0"); return 0; }
        int len=R[i]-L[i]+1;
        uint64_t th1=p1[R[i]]^p1[L[i]-1];
        uint64_t th2=p2[R[i]]^p2[L[i]-1];
        if(ccnt[k]!=len || h1[k]!=th1 || h2[k]!=th2){ puts("POINTS 0"); return 0; }
    }
    long long extra; if(out.nextInt(extra)){ puts("POINTS 0"); return 0; }
    double x=(double)cntE;
    double P;
    if(cntE==0) P=100.0;
    else {
        double Plow=100.0*(1.0-x/2200000.0);
        if(Plow<=60.0) P=max(0.0,Plow);
        else { P=60.0+log(880000.0/x); if(P>100.0)P=100.0; }
    }
    if(P<0)P=0; if(P>100)P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
