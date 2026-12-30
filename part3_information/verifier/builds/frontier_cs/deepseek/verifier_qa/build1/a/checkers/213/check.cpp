#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    string data; size_t pos=0; bool ok=true;
    explicit Scanner(const string& path, size_t cap = 32u*1024*1024) {
        FILE* f = fopen(path.c_str(), "rb");
        if (!f) { ok=false; return; }
        fseek(f, 0, SEEK_END); long sz = ftell(f); fseek(f, 0, SEEK_SET);
        if (sz < 0) { fclose(f); ok=false; return; }
        if ((size_t)sz > cap) sz = (long)cap;
        data.resize((size_t)sz);
        size_t rd = fread(data.data(), 1, (size_t)sz, f); data.resize(rd); fclose(f);
    }
    void skip(){ while(pos<data.size() && isspace((unsigned char)data[pos])) pos++; }
    bool eof(){ skip(); return pos>=data.size(); }
    bool nextInt(long long &v){
        skip(); if(pos>=data.size()) return false; size_t i=pos; int sign=1;
        if(data[i]=='+'||data[i]=='-'){ if(data[i]=='-') sign=-1; i++; }
        if(i>=data.size() || !isdigit((unsigned char)data[i])) return false;
        long long x=0;
        while(i<data.size() && isdigit((unsigned char)data[i])){ if(x>(LLONG_MAX-9)/10) return false; x=x*10+(data[i]-'0'); i++; }
        v=sign*x; pos=i; return true;
    }
};

int main(int argc,char**argv){
    if(argc<3){printf("POINTS 0\n");return 0;}
    try{
        Scanner in(argv[1]), out(argv[2]);
        long long n; if(!in.nextInt(n)||n<1||n>1000){printf("POINTS 0\n");return 0;}
        vector<int> a(n+1); vector<char> used(n+1,0);
        for(long long i=1;i<=n;i++){ long long v; if(!in.nextInt(v)||v<1||v>n||used[v]){printf("POINTS 0\n");return 0;} used[v]=1; a[i]=(int)v; }
        long long x; if(!out.nextInt(x)||x<1||x>n){printf("POINTS 0\n");return 0;}
        long long m; if(!out.nextInt(m)||m<0||m>230LL*n){printf("POINTS 0\n");return 0;}
        vector<int> cur(a.begin()+1,a.end());
        for(long long t=0;t<m;t++){
            long long l,r,d;
            if(!out.nextInt(l)||!out.nextInt(r)||!out.nextInt(d)){printf("POINTS 0\n");return 0;}
            if(l<1||r>n||l>r||(r-l+1)!=x||(d!=0&&d!=1)){printf("POINTS 0\n");return 0;}
            int L=(int)l-1,R=(int)r-1;
            if(d==0){ // left shift: first goes to end
                int tmp=cur[L];
                for(int i=L;i<R;i++) cur[i]=cur[i+1];
                cur[R]=tmp;
            } else { // right shift: last goes to front
                int tmp=cur[R];
                for(int i=R;i>L;i--) cur[i]=cur[i-1];
                cur[L]=tmp;
            }
        }
        if(!out.eof()){printf("POINTS 0\n");return 0;}
        for(long long i=0;i<n;i++) if(cur[i]!=i+1){printf("POINTS 0\n");return 0;}
        double P;
        if(m==0) P=100.0;
        else{
            double nnd=(double)n, T=(double)m;
            double L=60.0*max(0.0,(230.0*nnd-T)/(207.0*nnd));
            if(L<=60.0) P=L;
            else { double r=23.0*nnd/T; P=60.0+log(r); if(P>100.0)P=100.0; }
        }
        if(P<0)P=0;
        if(P>100)P=100;
        printf("POINTS %.6f\n",P);
    }catch(...){printf("POINTS 0\n");}
    return 0;
}
