#include <bits/stdc++.h>
using namespace std;

int main(int argc,char**argv){
    ios::sync_with_stdio(false);
    if(argc<4){ printf("POINTS 0\n"); return 0; }
    ifstream fin(argv[1]); if(!fin){printf("POINTS 0\n");return 0;}
    int n; if(!(fin>>n)){printf("POINTS 0\n");return 0;}
    // reference R
    double R=0; bool haveR=false;
    { ifstream rf(argv[3]); if(rf>>R){ haveR=true; } }
    // read output tokens with a size cap
    ifstream fout(argv[2],ios::binary);
    string data; {
        const size_t CAP=64u*1024*1024;
        char buf[65536];
        while(fout && data.size()<CAP){
            fout.read(buf,sizeof(buf));
            streamsize got=fout.gcount(); if(got<=0)break;
            data.append(buf,(size_t)got);
            if(data.size()>CAP){ printf("POINTS 0\n"); return 0; }
        }
    }
    // parse doubles manually using strtod for robustness
    const char* p=data.c_str();
    const char* end=p+data.size();
    auto skipws=[&](){ while(p<end && isspace((unsigned char)*p)) p++; };
    auto readDouble=[&](double &v)->bool{
        skipws();
        if(p>=end) return false;
        char* q=nullptr;
        errno=0;
        v=strtod(p,&q);
        if(q==p) return false;
        p=q;
        return true;
    };
    double X;
    if(!readDouble(X)){ printf("POINTS 0\n"); return 0; }
    if(!isfinite(X)){ printf("POINTS 0\n"); return 0; }
    vector<array<double,3>> pts(n);
    for(int i=0;i<n;i++){
        for(int k=0;k<3;k++){
            double v;
            if(!readDouble(v) || !isfinite(v)){ printf("POINTS 0\n"); return 0; }
            pts[i][k]=v;
        }
    }
    // validate inside unit sphere (absolute/relative 1e-9)
    for(int i=0;i<n;i++){
        double d2=pts[i][0]*pts[i][0]+pts[i][1]*pts[i][1]+pts[i][2]*pts[i][2];
        if(d2 > 1.0 + 1e-9*max(1.0,1.0)) { printf("POINTS 0\n"); return 0; }
    }
    // actual minimum pairwise distance
    double md2=1e300;
    for(int i=0;i<n;i++){
        for(int j=i+1;j<n;j++){
            double dx=pts[i][0]-pts[j][0], dy=pts[i][1]-pts[j][1], dz=pts[i][2]-pts[j][2];
            double d2=dx*dx+dy*dy+dz*dz;
            if(d2<md2) md2=d2;
        }
    }
    double act = sqrt(max(0.0,md2));
    if(n<2) act=0;
    double tol=1e-6*max(1.0, act);
    if(fabs(X-act) > tol){ printf("POINTS 0\n"); return 0; }
    if(!haveR || !(R>0)){ printf("POINTS 0\n"); return 0; }
    double P;
    if(X<=0.0){ P=0.0; }
    else {
        double r = X/R;
        double low = 60.0*r;
        if(low <= 60.0) P = low;
        else P = min(100.0, 60.0 + log(r));
    }
    if(!isfinite(P)) P=0;
    P=max(0.0,min(100.0,P));
    printf("POINTS %.10f\n",P);
    return 0;
}
