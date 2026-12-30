#include <bits/stdc++.h>
using namespace std;
typedef unsigned long long ull;

struct Scanner {
    string data; size_t pos=0; bool truncated=false;
    explicit Scanner(const string& path, size_t cap=64u*1024*1024){
        FILE* f=fopen(path.c_str(),"rb"); if(!f) return;
        fseek(f,0,SEEK_END); long sz=ftell(f); fseek(f,0,SEEK_SET);
        if(sz<0){fclose(f);return;}
        if((size_t)sz>cap){truncated=true; sz=(long)cap;}
        data.resize((size_t)sz); size_t rd=fread(data.data(),1,(size_t)sz,f); data.resize(rd); fclose(f);
    }
    void skip(){while(pos<data.size()&&isspace((unsigned char)data[pos]))pos++;}
    bool eof(){skip();return pos>=data.size();}
    bool nextInt(long long&v){
        skip(); if(pos>=data.size())return false; size_t i=pos; int sign=1;
        if(data[i]=='+'||data[i]=='-'){if(data[i]=='-')sign=-1;i++;}
        if(i>=data.size()||!isdigit((unsigned char)data[i]))return false;
        long long x=0;
        while(i<data.size()&&isdigit((unsigned char)data[i])){if(x>(LLONG_MAX-9)/10)return false;x=x*10+(data[i]-'0');i++;}
        v=sign*x;pos=i;return true;
    }
};

static ull splitmix64(ull x){
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

struct SetStat { long long mn,mx,sz,sum,sq; ull xr, xr2; };

int main(int argc,char**argv){
    if(argc<3){printf("POINTS 0\n");return 0;}
    try{
        Scanner in(argv[1]), out(argv[2]);
        if(out.truncated){printf("POINTS 0\n");return 0;}
        long long n,q;
        if(!in.nextInt(n)||!in.nextInt(q)||n<1||n>4096||q<1||q>65536){printf("POINTS 0\n");return 0;}
        vector<int> a(n+1);
        vector<char> used(n+1,0);
        for(long long i=1;i<=n;i++){ long long v; if(!in.nextInt(v)||v<1||v>n||used[v]){printf("POINTS 0\n");return 0;} used[v]=1; a[i]=(int)v; }
        vector<long long> psum(n+1,0), psq(n+1,0);
        vector<ull> pxor(n+1,0), pxor2(n+1,0);
        vector<ull> rv(n+1), rv2(n+1);
        for(long long v=1;v<=n;v++){ rv[v]=splitmix64((ull)v*0x100000001b3ULL+0x123456789abcdefULL); rv2[v]=splitmix64((ull)v*0xD1B54A32D192ED03ULL+0xF1357AEA2E62A9C5ULL); }
        for(long long i=1;i<=n;i++){
            long long v=a[i];
            psum[i]=psum[i-1]+v;
            psq[i]=psq[i-1]+v*v;
            pxor[i]=pxor[i-1]^rv[v];
            pxor2[i]=pxor2[i-1]^rv2[v];
        }
        struct Req { int l,r; };
        vector<Req> reqs(q);
        for(long long i=0;i<q;i++){
            long long l,r; if(!in.nextInt(l)||!in.nextInt(r)||l<1||r>n||l>r){printf("POINTS 0\n");return 0;}
            reqs[i]={(int)l,(int)r};
        }

        long long cntE;
        if(!out.nextInt(cntE)||cntE<n||cntE>2200000LL){printf("POINTS 0\n");return 0;}
        long long ops=cntE-n;
        vector<SetStat> st;
        st.reserve((size_t)cntE+1);
        // initial sets
        st.push_back({0,0,0,0,0,0,0}); // dummy index 0
        for(long long i=1;i<=n;i++){
            long long v=a[i];
            st.push_back({v,v,1,v,v*v,rv[v],rv2[v]});
        }
        long long cur=n;
        for(long long t=0;t<ops;t++){
            long long u,v;
            if(!out.nextInt(u)||!out.nextInt(v)){printf("POINTS 0\n");return 0;}
            if(u<1||u>cur||v<1||v>cur){printf("POINTS 0\n");return 0;}
            SetStat &A=st[u], &B=st[v];
            if(!(A.mx < B.mn)){printf("POINTS 0\n");return 0;}
            SetStat C;
            C.mn=A.mn; C.mx=B.mx; C.sz=A.sz+B.sz;
            C.sum=A.sum+B.sum; C.sq=A.sq+B.sq; C.xr=A.xr^B.xr; C.xr2=A.xr2^B.xr2;
            st.push_back(C);
            cur++;
        }
        for(long long i=0;i<q;i++){
            long long k; if(!out.nextInt(k)||k<1||k>cur){printf("POINTS 0\n");return 0;}
            const SetStat &s=st[k];
            int l=reqs[i].l, r=reqs[i].r;
            long long sz=r-l+1;
            long long sm=psum[r]-psum[l-1];
            long long sq=psq[r]-psq[l-1];
            ull xr=pxor[r]^pxor[l-1];
            ull xr2=pxor2[r]^pxor2[l-1];
            if(s.sz!=sz||s.sum!=sm||s.sq!=sq||s.xr!=xr||s.xr2!=xr2){printf("POINTS 0\n");return 0;}
        }
        if(!out.eof()){printf("POINTS 0\n");return 0;}
        double x=(double)cntE;
        double P;
        if(cntE==0) P=100.0;
        else {
            double Plow=100.0*(1.0-x/2200000.0);
            if(Plow<=60.0) P=max(0.0,Plow);
            else { double r=880000.0/x; P=60.0+log(r); if(P>100.0)P=100.0; }
        }
        if(!std::isfinite(P))P=0;
        if(P<0)P=0;
        if(P>100)P=100;
        printf("POINTS %.6f\n",P);
    }catch(...){printf("POINTS 0\n");}
    return 0;
}
