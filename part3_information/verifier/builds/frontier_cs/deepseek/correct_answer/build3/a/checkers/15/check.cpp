#include <bits/stdc++.h>
using namespace std;

struct Scan {
    FILE* f; int c;
    Scan(const char* p){ f=fopen(p,"rb"); c=0; }
    ~Scan(){ if(f) fclose(f); }
    int readch(){ if(c){ int r=c; c=0; return r; } return fgetc(f); }
    bool nextInt(long long &x){
        int ch=readch();
        while(ch!=EOF && (ch==' '||ch=='\n'||ch=='\r'||ch=='\t')) ch=fgetc(f);
        if(ch==EOF) return false;
        bool neg=false; if(ch=='-'){ neg=true; ch=fgetc(f); }
        if(ch<'0'||ch>'9') return false;
        x=0; int nd=0; while(ch>='0'&&ch<='9'){ if(++nd>18) return false; x=x*10+(ch-'0'); ch=fgetc(f); }
        if(ch!=EOF) c=ch;
        if(neg) x=-x;
        return true;
    }
};

int main(int argc,char**argv){
    if(argc<4){ puts("POINTS 0"); return 0; }
    Scan in(argv[1]);
    long long n;
    if(!in.nextInt(n) || n<3 || n>1000){ puts("POINTS 0"); return 0; }
    vector<int> p(n);
    for(int i=0;i<n;i++){ long long v; if(!in.nextInt(v)||v<1||v>n){puts("POINTS 0");return 0;} p[i]=(int)v; }
    // validate permutation
    { vector<char> seen(n+1,0); for(int v:p){ if(seen[v]){puts("POINTS 0");return 0;} seen[v]=1; } }
    vector<int> target(n);
    if(n==3){
        vector<int> q={p[2],p[1],p[0]}; // op(1,1)
        target = (lexicographical_compare(q.begin(),q.end(),p.begin(),p.end()) ? q : p);
    } else {
        for(int i=0;i<n;i++) target[i]=i+1;
    }
    Scan out(argv[2]);
    long long m;
    if(!out.nextInt(m)){ puts("POINTS 0"); return 0; }
    if(m<0 || m>4LL*n){ puts("POINTS 0"); return 0; }
    vector<int> cur=p;
    vector<int> tmp; tmp.reserve(n);
    for(long long t=0;t<m;t++){
        long long x,y;
        if(!out.nextInt(x)||!out.nextInt(y)){ puts("POINTS 0"); return 0; }
        if(x<=0||y<=0||x+y>=n){ puts("POINTS 0"); return 0; }
        tmp.clear();
        int xs=(int)x, ys=(int)y;
        for(int i=n-ys;i<n;i++) tmp.push_back(cur[i]);
        for(int i=xs;i<n-ys;i++) tmp.push_back(cur[i]);
        for(int i=0;i<xs;i++) tmp.push_back(cur[i]);
        cur.swap(tmp);
    }
    long long extra;
    if(out.nextInt(extra)){ /* extra token -> malformed */ puts("POINTS 0"); return 0; }
    if(cur!=target){ puts("POINTS 0"); return 0; }
    double P;
    if(m==0){ P=100.0; }
    else {
        double a=2.0*n+1.0;
        double L=60.0*max(0.0,(4.0*n-(double)m)/(2.0*n-1.0));
        if(L<=60.0) P=max(0.0,L);
        else { P=60.0+log(a/(double)m); if(P>100.0)P=100.0; }
    }
    if(P<0)P=0; if(P>100)P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
