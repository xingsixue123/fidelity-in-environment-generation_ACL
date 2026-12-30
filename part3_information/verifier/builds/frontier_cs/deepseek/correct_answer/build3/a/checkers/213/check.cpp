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
        bool neg=false; if(ch=='-'){ neg=true; ch=fgetc(f);} if(ch<'0'||ch>'9') return false;
        x=0; int nd=0; while(ch>='0'&&ch<='9'){ if(++nd>18) return false; x=x*10+(ch-'0'); ch=fgetc(f);} if(ch!=EOF)c=ch; if(neg)x=-x; return true;
    }
};
int main(int argc,char**argv){
    if(argc<4){ puts("POINTS 0"); return 0; }
    Scan in(argv[1]);
    long long n; if(!in.nextInt(n)||n<1||n>1000){ puts("POINTS 0"); return 0; }
    vector<int> a(n);
    for(int i=0;i<n;i++){ long long v; if(!in.nextInt(v)||v<1||v>n){puts("POINTS 0");return 0;} a[i]=(int)v; }
    { vector<char> seen(n+1,0); for(int v:a){ if(seen[v]){puts("POINTS 0");return 0;} seen[v]=1; } }
    Scan out(argv[2]);
    long long x,m;
    if(!out.nextInt(x)||!out.nextInt(m)){ puts("POINTS 0"); return 0; }
    if(x<1||x>n){ puts("POINTS 0"); return 0; }
    if(m<0||m>230LL*n){ puts("POINTS 0"); return 0; }
    vector<int> cur=a, tmp; tmp.reserve(n);
    for(long long t=0;t<m;t++){
        long long l,r,d;
        if(!out.nextInt(l)||!out.nextInt(r)||!out.nextInt(d)){ puts("POINTS 0"); return 0; }
        if(l<1||r>n||l>r||r-l+1!=x||(d!=0&&d!=1)){ puts("POINTS 0"); return 0; }
        int L=(int)l-1, R=(int)r-1;
        tmp.clear();
        if(d==0){
            for(int i=L+1;i<=R;i++) tmp.push_back(cur[i]);
            tmp.push_back(cur[L]);
        } else {
            tmp.push_back(cur[R]);
            for(int i=L;i<R;i++) tmp.push_back(cur[i]);
        }
        for(int i=0;i<x;i++) cur[L+i]=tmp[i];
    }
    long long extra; if(out.nextInt(extra)){ puts("POINTS 0"); return 0; }
    for(int i=0;i<n;i++) if(cur[i]!=i+1){ puts("POINTS 0"); return 0; }
    double P;
    if(m==0) P=100.0;
    else {
        double T=(double)m;
        double Plow=60.0*max(0.0,(230.0*n-T)/(207.0*n));
        if(Plow<=60.0) P=max(0.0,Plow);
        else { P=60.0+log(23.0*n/T); if(P>100.0)P=100.0; }
    }
    if(P<0)P=0; if(P>100)P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
