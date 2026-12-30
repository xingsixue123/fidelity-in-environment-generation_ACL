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
    bool nextInt(long long &v){
        if(!hasNext()) return false;
        bool neg=false;
        if(data[pos]=='+'||data[pos]=='-'){neg=(data[pos]=='-');pos++;}
        if(pos>=data.size() || !isdigit((unsigned char)data[pos])){ok=false;return false;}
        long long x=0;
        while(pos<data.size() && isdigit((unsigned char)data[pos])){
            if(x>(LLONG_MAX-9)/10){ok=false;return false;}
            x=x*10+(data[pos]-'0');pos++;
        }
        v=neg?-x:x; return true;
    }
    bool nextDouble(double &v){
        if(!hasNext()) return false;
        size_t st=pos;
        while(pos<data.size() && !isspace((unsigned char)data[pos])) pos++;
        string tok=data.substr(st,pos-st);
        try{ size_t idx=0; v=stod(tok,&idx); if(idx!=tok.size()){ok=false;return false;} }
        catch(...){ ok=false; return false; }
        return true;
    }
};
static double clampP(double v){if(!isfinite(v))return 0;return max(0.0,min(100.0,v));}
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    Scanner in=Scanner::fromFile(argv[1],64ull<<20);
    Scanner out=Scanner::fromFile(argv[2],8ull<<20);
    Scanner ref=Scanner::fromFile(argv[3],64ull<<20);
    if(!in.ok||!out.ok){printf("POINTS 0\n");return 0;}
    long long n; if(!in.nextInt(n)||n<2||n>1000){printf("POINTS 0\n");return 0;}
    // reference R
    double R=0; bool refok=ref.ok && ref.nextDouble(R) && isfinite(R) && R>0;
    if(!refok){ // grader failure; report 0 (owner: missing/non-positive is a grader failure)
        printf("POINTS 0\n"); return 0;
    }
    double X; if(!out.nextDouble(X)||!isfinite(X)||X<0){printf("POINTS 0\n");return 0;}
    vector<double> x(n),y(n),z(n);
    for(long long i=0;i<n;i++){
        if(!out.nextDouble(x[i])||!out.nextDouble(y[i])||!out.nextDouble(z[i])){printf("POINTS 0\n");return 0;}
        if(!isfinite(x[i])||!isfinite(y[i])||!isfinite(z[i])){printf("POINTS 0\n");return 0;}
    }
    if(out.hasNext()){printf("POINTS 0\n");return 0;}
    // inside unit sphere with tolerance 1e-9 (abs or rel)
    const double eps=1e-9;
    for(long long i=0;i<n;i++){
        double r2=x[i]*x[i]+y[i]*y[i]+z[i]*z[i];
        if(r2>1.0+1e-7){printf("POINTS 0\n");return 0;}
        // statement: |r^2-1| <= 1e-9? It says coordinates satisfy xi^2+... <= 1, with abs or rel error <=1e-9.
        // We only need to reject points clearly outside; small numerical overshoot is tolerated.
        if(r2>1.0){
            double over=sqrt(r2)-1.0;
            if(over>eps){printf("POINTS 0\n");return 0;}
        }
    }
    // actual minimum pairwise distance
    double actual=1e300;
    for(long long i=0;i<n;i++){
        for(long long j=i+1;j<n;j++){
            double dx=x[i]-x[j], dy=y[i]-y[j], dz=z[i]-z[j];
            double d=sqrt(dx*dx+dy*dy+dz*dz);
            if(d<actual) actual=d;
        }
    }
    // claimed must match actual within 1e-6 (absolute or relative)
    double diff=fabs(X-actual);
    double tol=1e-6*max(1.0,fabs(actual));
    if(diff>tol){printf("POINTS 0\n");return 0;}
    // Score: L=60*X/R; if L<=60 keep L; else min(100,60+ln(X/R))
    double L=60.0*X/R;
    double P;
    if(L<=60.0) P=max(0.0,L);
    else P=min(100.0,60.0+log(X/R));
    P=clampP(P);
    // Report P/100? The statement says "The checker reports P/100." But the environment wants POINTS in [0,100].
    // The task statement for this environment says print POINTS x with x in [0,100], which is the points.
    printf("POINTS %.10f\n",P);
    return 0;
}
