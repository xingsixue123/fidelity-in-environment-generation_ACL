#include <bits/stdc++.h>
using namespace std;
struct Scanner {
    string data; size_t pos=0; bool ok=true;
    static Scanner fromFile(const string& path, size_t cap){
        Scanner s; ifstream f(path, ios::binary);
        if(!f){ s.ok=false; return s; }
        f.seekg(0,ios::end); size_t sz=(size_t)f.tellg(); f.seekg(0,ios::beg);
        if(sz>cap){ s.ok=false; return s; }
        s.data.resize(sz); f.read(&s.data[0],sz);
        if(!f && sz) s.ok=false; return s;
    }
    bool hasNext(){ while(pos<data.size() && isspace((unsigned char)data[pos])) pos++; return pos<data.size(); }
    bool nextLong(long long &v){
        if(!hasNext()) return false;
        bool neg=false;
        if(data[pos]=='+'||data[pos]=='-'){neg=(data[pos]=='-');pos++;}
        if(pos>=data.size() || !isdigit((unsigned char)data[pos])){ok=false;return false;}
        unsigned long long x=0;
        while(pos<data.size() && isdigit((unsigned char)data[pos])){
            if(x>(ULLONG_MAX-9)/10){ok=false;return false;}
            x=x*10+(unsigned long long)(data[pos]-'0');pos++;
        }
        v=neg?-(long long)x:(long long)x; return true;
    }
};
static double clampP(double v){if(!isfinite(v))return 0;return max(0.0,min(100.0,v));}
static unsigned long long splitmix(unsigned long long x){
    x+=0x9e3779b97f4a7c15ULL;
    x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL;
    x=(x^(x>>27))*0x94d049bb133111ebULL;
    return x^(x>>31);
}
struct SSet{ int mn,mx; int sz; long long sum; unsigned long long h1,h2; };
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    const size_t CAP=(size_t)64*1024*1024;
    Scanner in=Scanner::fromFile(argv[1],64ull<<20);
    Scanner out=Scanner::fromFile(argv[2],CAP);
    if(!in.ok||!out.ok){printf("POINTS 0\n");return 0;}
    long long n,q; if(!in.nextLong(n)||!in.nextLong(q)){printf("POINTS 0\n");return 0;}
    if(n<1||n>4096||q<1||q>65536){printf("POINTS 0\n");return 0;}
    vector<int> a(n+1);
    vector<unsigned long long> vh1(n+1), vh2(n+1);
    for(int i=1;i<=n;i++){
        long long x; if(!in.nextLong(x)||x<1||x>n){printf("POINTS 0\n");return 0;}
        a[i]=(int)x;
        vh1[i]=splitmix(0x123456789abcdef0ULL ^ ((unsigned long long)i*0x9e3779b97f4a7c15ULL));
        vh2[i]=splitmix(0xfedcba9876543210ULL ^ ((unsigned long long)i*0xd1b54a32d192ed03ULL));
    }
    vector<int> ql(q), qr(q);
    for(int i=0;i<q;i++){
        long long l,r; if(!in.nextLong(l)||!in.nextLong(r)){printf("POINTS 0\n");return 0;}
        if(l<1||l>r||r>n){printf("POINTS 0\n");return 0;}
        ql[i]=(int)l; qr[i]=(int)r;
    }
    long long cntE;
    if(!out.nextLong(cntE)){printf("POINTS 0\n");return 0;}
    if(cntE<n || cntE>2200000LL){printf("POINTS 0\n");return 0;}
    vector<SSet> st((size_t)cntE+1);
    for(int i=1;i<=n;i++){
        st[i].mn=st[i].mx=a[i]; st[i].sz=1; st[i].sum=a[i];
        st[i].h1=vh1[a[i]]; st[i].h2=vh2[a[i]];
    }
    bool valid=true;
    long long ops=cntE-n;
    for(long long t=0;t<ops;t++){
        long long u,v; if(!out.nextLong(u)||!out.nextLong(v)){valid=false;break;}
        long long before=n+t; // current cnt = n+t, valid ids 1..before
        if(u<1||u>before||v<1||v>before){valid=false;break;}
        int iu=(int)u, iv=(int)v;
        if(st[iu].mx >= st[iv].mn){ valid=false; break; }
        int id=(int)before+1;
        st[id].mn=st[iu].mn;
        st[id].mx=st[iv].mx;
        st[id].sz=st[iu].sz+st[iv].sz;
        st[id].sum=st[iu].sum+st[iv].sum;
        st[id].h1=st[iu].h1 ^ st[iv].h1;
        st[id].h2=st[iu].h2 ^ st[iv].h2;
    }
    if(valid){
        // expected answer tokens
        vector<unsigned long long> pre1(n+1,0), pre2(n+1,0);
        vector<long long> psum(n+1,0);
        for(int i=1;i<=n;i++){ pre1[i]=pre1[i-1]^vh1[a[i]]; pre2[i]=pre2[i-1]^vh2[a[i]]; psum[i]=psum[i-1]+a[i]; }
        for(int i=0;i<q && valid;i++){
            long long k; if(!out.nextLong(k)||k<1||k>cntE){valid=false;break;}
            int kk=(int)k;
            if(st[kk].sz!=qr[i]-ql[i]+1){valid=false;break;}
            unsigned long long e1=pre1[qr[i]]^pre1[ql[i]-1];
            unsigned long long e2=pre2[qr[i]]^pre2[ql[i]-1];
            long long esum=psum[qr[i]]-psum[ql[i]-1];
            if(st[kk].h1!=e1||st[kk].h2!=e2||st[kk].sum!=esum){valid=false;break;}
        }
        if(valid && out.hasNext()) valid=false;
    }
    if(!valid){printf("POINTS 0\n");return 0;}
    double x=(double)cntE, refA=880000.0;
    double L=100.0*(1.0-x/2200000.0);
    double P;
    if(cntE==0) P=100.0;
    else if(L<=60.0) P=max(0.0,L);
    else P=min(100.0,60.0+log(refA/x));
    P=clampP(P);
    printf("POINTS %.10f\n",P);
    return 0;
}
