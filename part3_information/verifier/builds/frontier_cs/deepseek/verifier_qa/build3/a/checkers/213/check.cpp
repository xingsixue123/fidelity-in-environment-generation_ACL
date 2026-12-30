#include <bits/stdc++.h>
using namespace std;
struct Scanner {
    string data; size_t pos=0; bool ok=true;
    static Scanner fromFile(const string& path, size_t cap){
        Scanner s; ifstream f(path, ios::binary);
        if(!f){ s.ok=false; return s; }
        f.seekg(0,ios::end); size_t sz=(size_t)f.tellg(); f.seekg(0,ios::beg);
        if(sz>cap){ s.ok=false; return s; }
        s.data.resize(sz); f.read(&s.data[0], sz);
        if(!f && sz) s.ok=false; return s;
    }
    bool hasNext(){ while(pos<data.size() && isspace((unsigned char)data[pos])) pos++; return pos<data.size(); }
    bool nextInt(long long &v){
        if(!hasNext()) return false;
        bool neg=false;
        if(data[pos]=='+'||data[pos]=='-'){ neg=(data[pos]=='-'); pos++; }
        if(pos>=data.size() || !isdigit((unsigned char)data[pos])){ ok=false; return false; }
        long long x=0;
        while(pos<data.size() && isdigit((unsigned char)data[pos])){
            if(x>(LLONG_MAX-9)/10){ ok=false; return false; }
            x=x*10+(data[pos]-'0'); pos++;
        }
        v=neg?-x:x; return true;
    }
};
static double clampP(double p){ if(!isfinite(p))return 0; return max(0.0,min(100.0,p)); }
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    Scanner in=Scanner::fromFile(argv[1],64ull<<20);
    Scanner out=Scanner::fromFile(argv[2], 8ull<<20);
    if(!in.ok||!out.ok){printf("POINTS 0\n");return 0;}
    long long n; if(!in.nextInt(n)||n<1){printf("POINTS 0\n");return 0;}
    vector<long long> a(n);
    for(long long i=0;i<n;i++) if(!in.nextInt(a[i])){printf("POINTS 0\n");return 0;}
    long long x; if(!out.nextInt(x)||x<1||x>n){printf("POINTS 0\n");return 0;}
    long long m; if(!out.nextInt(m)||m<0||m>230LL*n){printf("POINTS 0\n");return 0;}
    bool valid=true;
    for(long long t=0;t<m && valid;t++){
        long long l,r,d;
        if(!out.nextInt(l)||!out.nextInt(r)||!out.nextInt(d)){valid=false;break;}
        if(!(1<=l && l<=r && r<=n)){valid=false;break;}
        if(r-l+1!=x){valid=false;break;}
        if(d!=0 && d!=1){valid=false;break;}
        long long len=r-l; // 0-index l-1 .. r-1
        if(d==0){ // left shift by 1: positions l..r become old l+1..r, old l
            long long first=a[l-1];
            for(long long i=l-1;i<r-1;i++) a[i]=a[i+1];
            a[r-1]=first;
        } else {
            long long last=a[r-1];
            for(long long i=r-1;i>l-1;i--) a[i]=a[i-1];
            a[l-1]=last;
        }
        (void)len;
    }
    if(valid && out.hasNext()) valid=false;
    if(valid){
        for(long long i=0;i<n;i++) if(a[i]!=i+1){valid=false;break;}
    }
    if(!valid){printf("POINTS 0\n");return 0;}
    double P;
    if(m==0) P=100.0;
    else {
        double nn=(double)n;
        double L=60.0*max(0.0,(230.0*nn-(double)m)/(207.0*nn));
        if(L<=60.0) P=max(0.0,L);
        else P=min(100.0,60.0+log(23.0*nn/(double)m));
    }
    P=clampP(P);
    printf("POINTS %.10f\n",P);
    return 0;
}
