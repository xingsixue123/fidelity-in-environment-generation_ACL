#include <bits/stdc++.h>
using namespace std;

static bool readAllDoubles(const char* path, vector<long double>& out){
    FILE* f=fopen(path,"rb"); if(!f) return false;
    fseek(f,0,SEEK_END); long long sz=ftell(f); fseek(f,0,SEEK_SET);
    if(sz<0 || sz>(long long)20*1024*1024){ fclose(f); return false; }
    string s; s.resize(sz); size_t got=fread(&s[0],1,sz,f); fclose(f); s.resize(got);
    const char* p=s.c_str(); const char* end=p+s.size();
    while(p<end){
        while(p<end && isspace((unsigned char)*p)) p++;
        if(p>=end) break;
        char* q; errno=0;
        long double v=strtold(p,&q);
        if(q==p) return false;
        out.push_back(v);
        p=q;
    }
    return true;
}

int main(int argc,char**argv){
    if(argc<4){ puts("POINTS 0"); return 0; }
    long long n=0; { FILE* f=fopen(argv[1],"rb"); if(!f){puts("POINTS 0");return 0;} if(fscanf(f,"%lld",&n)!=1){fclose(f);puts("POINTS 0");return 0;} fclose(f);} 
    if(n<2 || n>1000){ puts("POINTS 0"); return 0; }
    vector<long double> vals;
    if(!readAllDoubles(argv[2],vals)){ puts("POINTS 0"); return 0; }
    if((long long)vals.size() < 1+3*n){ puts("POINTS 0"); return 0; }
    if((long long)vals.size() != 1+3*n){ puts("POINTS 0"); return 0; }
    for(long double v: vals) if(!isfinite((double)v)){ puts("POINTS 0"); return 0; }
    long double X=vals[0];
    if(X<0){ puts("POINTS 0"); return 0; }
    vector<array<long double,3>> p(n);
    for(long long i=0;i<n;i++){ p[i]={vals[1+3*i],vals[2+3*i],vals[3+3*i]}; }
    const long double TOL=1e-9L;
    for(long long i=0;i<n;i++){
        long double r2=p[i][0]*p[i][0]+p[i][1]*p[i][1]+p[i][2]*p[i][2];
        if(!(r2 <= 1.0L + 2*TOL)){ puts("POINTS 0"); return 0; }
    }
    long double D=1e100L;
    for(long long i=0;i<n;i++) for(long long j=i+1;j<n;j++){
        long double dx=p[i][0]-p[j][0], dy=p[i][1]-p[j][1], dz=p[i][2]-p[j][2];
        long double d2=dx*dx+dy*dy+dz*dz;
        if(d2<D) D=d2;
    }
    if(n>=2){ D=sqrtl(max((long double)0.0L,D)); }
    long double diff=fabsl(X-D);
    long double tol=1e-6L*max((long double)1.0L, fabsl(D));
    if(!(diff<=tol)){ puts("POINTS 0"); return 0; }
    long double R=0;
    {
        FILE* f=fopen(argv[3],"rb");
        if(f){ char buf[256]; if(fgets(buf,sizeof(buf),f)){ char* q; R=strtold(buf,&q); if(q==buf) R=0; } fclose(f);} 
    }
    if(!(R>0) || !isfinite((double)R)){ puts("POINTS 0"); return 0; }
    long double P;
    if(X<=R) P=60.0L*X/R;
    else { P=60.0L+logl(X/R); if(P>100.0L) P=100.0L; }
    if(P<0) P=0; if(P>100) P=100;
    printf("POINTS %.10Lf\n",P);
    return 0;
}
