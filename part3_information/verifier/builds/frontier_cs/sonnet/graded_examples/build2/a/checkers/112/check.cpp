// Checker for problem 112 (SphereSpread: maximise the minimum pairwise distance of n points in the unit ball).
// Usage: check <in> <out> <ref>; ref file: first token = reference distance R (the 60-point level).
#include <bits/stdc++.h>
using namespace std;

static void finish(double p, const char* msg){
    if(!(p>=0)) p=0; if(p>100) p=100;
    if(msg && *msg) printf("%s\n", msg);
    printf("POINTS %.9f\n", p);
    exit(0);
}

static bool readReal(FILE* f, double& v){
    char buf[80]; 
    // read a whitespace separated token
    int c; size_t k=0;
    while((c=fgetc(f))!=EOF && isspace(c)) {}
    if(c==EOF) return false;
    bool ok=true;
    while(c!=EOF && !isspace(c)){ if(k<sizeof(buf)-1) buf[k++]=(char)c; else ok=false; c=fgetc(f); }
    buf[k]=0; if(!ok) return false;
    // forbid hex floats, inf, nan
    for(size_t i=0;i<k;i++){ char ch=buf[i]; if(!(isdigit((unsigned char)ch)||ch=='+'||ch=='-'||ch=='.'||ch=='e'||ch=='E')) return false; }
    char* end; v=strtod(buf,&end);
    if(*end!=0) return false;
    if(!isfinite(v)) return false;
    return true;
}

int main(int argc, char** argv){
    if(argc<3) finish(0,"usage");
    int n; { FILE* fi=fopen(argv[1],"rb"); if(!fi) finish(0,"cannot open input"); if(fscanf(fi,"%d",&n)!=1||n<2) finish(0,"bad input"); fclose(fi); }
    double R=-1;
    if(argc>=4){ FILE* fr=fopen(argv[3],"rb"); if(fr){ double v; if(fscanf(fr,"%lf",&v)==1 && v>0 && isfinite(v)) R=v; fclose(fr);} }
    if(R<=0){
        // Fallback only (every shipped test has a ref file): log-log interpolation/extrapolation of the
        // reference distances used for the shipped tests.
        static const double T[][2]={
    {123, 0.310910750923},
    {234, 0.227764848449},
    {345, 0.181589030877},
    {456, 0.158766255564},
    {527, 0.148404073832},
    {567, 0.143062578122},
    {678, 0.130011073387},
    {789, 0.118533858297},
    {890, 0.112044825818},
    {990, 0.106563869731},
    {991, 0.106222361759},
    {992, 0.106341402758},
    {993, 0.106403442484},
    {994, 0.105696276475},
    {995, 0.105842245854},
    {996, 0.105833563934},
    {997, 0.105709182612},
    {998, 0.105390442144},
    {999, 0.106079338378},
    {1000, 0.105173629327}
        };
        const int M=sizeof(T)/sizeof(T[0]);
        int i=0; while(i+2<M && T[i+1][0]<n) i++;
        double x0=log(T[i][0]), x1=log(T[i+1][0]), y0=log(T[i][1]), y1=log(T[i+1][1]);
        R=exp(y0+(y1-y0)*(log((double)n)-x0)/(x1-x0));
        if(R>2.0) R=2.0;
    }
    FILE* fo=fopen(argv[2],"rb"); if(!fo) finish(0,"cannot open output");
    { fseek(fo,0,SEEK_END); long sz=ftell(fo); fseek(fo,0,SEEK_SET); if(sz>16000000) finish(0,"output too large"); }
    double claimed; if(!readReal(fo,claimed)) finish(0,"cannot read min_dist");
    vector<array<double,3>> P(n);
    for(int i=0;i<n;i++) for(int k=0;k<3;k++){ if(!readReal(fo,P[i][k])) finish(0,"cannot read coordinates"); }
    { int c; bool extra=false; while((c=fgetc(fo))!=EOF) if(!isspace(c)) { extra=true; break; }
      if(extra) finish(0,"extra data after the coordinates"); }
    fclose(fo);
    for(int i=0;i<n;i++){
        long double r2=0; for(int k=0;k<3;k++) r2+=(long double)P[i][k]*P[i][k];
        if(r2>1.0L+1e-9L) { char m[100]; snprintf(m,sizeof m,"point %d outside the unit sphere",i+1); finish(0,m); }
    }
    long double best=1e18L;
    for(int i=0;i<n;i++) for(int j=i+1;j<n;j++){
        long double dx=(long double)P[i][0]-P[j][0], dy=(long double)P[i][1]-P[j][1], dz=(long double)P[i][2]-P[j][2];
        long double d2=dx*dx+dy*dy+dz*dz; if(d2<best) best=d2;
    }
    double X=(double)sqrtl(best);
    double err=fabs(claimed-X);
    if(!(err<=1e-6 || err<=1e-6*fabs(X))) { char m[160]; snprintf(m,sizeof m,"claimed min_dist %.12g differs from actual %.12g",claimed,X); finish(0,m); }
    double L=60*X/R, Pt;
    if(L<=60) Pt=L; else Pt=min(100.0,60+log(X/R));
    char m[100]; snprintf(m,sizeof m,"X=%.12g R=%.12g",X,R);
    finish(Pt,m);
}
