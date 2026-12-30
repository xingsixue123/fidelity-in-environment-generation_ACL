#include <bits/stdc++.h>
using namespace std;
static string slurp(const char* path,bool&trunc){
    trunc=false; FILE*f=fopen(path,"rb"); if(!f) return {};
    const size_t CAP=64ull<<20; string s; s.reserve(1<<20); char buf[1<<16]; size_t total=0;
    while(total<CAP){ size_t want=min(sizeof(buf),CAP-total); size_t n=fread(buf,1,want,f); if(!n)break; s.append(buf,n); total+=n; }
    if(total==CAP){ char c; if(fread(&c,1,1,f)==1) trunc=true; }
    fclose(f); return s;
}
struct Tok{ const string&s; size_t i=0; Tok(const string&x):s(x){}
    bool next(string&o){ while(i<s.size()&&isspace((unsigned char)s[i]))++i; if(i>=s.size())return false; size_t j=i; while(j<s.size()&&!isspace((unsigned char)s[j]))++j; o.assign(s,i,j-i); i=j; return true; } };
static bool pd(const string&t,double&v){ if(t.empty())return false; errno=0; char*e=nullptr; double x=strtod(t.c_str(),&e); if(errno||e!=t.c_str()+t.size()||!isfinite(x))return false; v=x; return true; }
int main(int argc,char**argv){
    if(argc<3){ printf("POINTS 0\n"); return 0; }
    ifstream in(argv[1]); int n; if(!(in>>n)||n<1){ printf("POINTS 0\n"); return 0; }
    bool trunc=false; string data=slurp(argv[2],trunc); if(trunc){ printf("POINTS 0\n"); return 0; }
    Tok tk(data); string t;
    vector<array<double,3>> c; c.reserve(n);
    const double TOL=1e-12;
    for(int i=0;i<n;i++){
        array<double,3> p;
        for(int k=0;k<3;k++){ if(!tk.next(t)||!pd(t,p[k])){ printf("POINTS 0\n"); return 0; } }
        for(int k=0;k<3;k++){ if(p[k] < -TOL || p[k] > 1.0+TOL){ printf("POINTS 0\n"); return 0; } p[k]=min(1.0,max(0.0,p[k])); }
        c.push_back(p);
    }
    if(tk.next(t)){ printf("POINTS 0\n"); return 0; }

    double rho=1e100;
    for(int i=0;i<n;i++){
        for(int k=0;k<3;k++){
            rho=min(rho,c[i][k]);
            rho=min(rho,1.0-c[i][k]);
        }
        for(int j=i+1;j<n;j++){
            double dx=c[i][0]-c[j][0], dy=c[i][1]-c[j][1], dz=c[i][2]-c[j][2];
            double d=sqrt(dx*dx+dy*dy+dz*dz);
            rho=min(rho,0.5*d);
        }
    }
    if(!isfinite(rho) || rho<0) rho=0;

    double B=0,R=0;
    if(argc>=4){ FILE*f=fopen(argv[3],"rb"); if(f){ if(fscanf(f,"%lf %lf",&B,&R)!=2){ B=R=0; } fclose(f);} }
    double P=0;
    if(!(isfinite(B)&&isfinite(R))){ printf("POINTS 0\n"); return 0; }
    if(R<=B+1e-15){
        P=(rho+1e-18>=R)?60.0:0.0;
    } else {
        double L=60.0*max(0.0,(rho-B)/(R-B));
        if(L<=60.0) P=L;
        else {
            double r=rho/R;
            P=min(100.0,60.0+log(r));
        }
    }
    P=min(100.0,max(0.0,P));
    printf("POINTS %.12f\n",P);
    return 0;
}
