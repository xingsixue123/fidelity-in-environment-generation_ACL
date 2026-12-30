#include <bits/stdc++.h>
using namespace std;
static bool readAll(const string& path, vector<string>& tok){
    ifstream f(path,ios::binary); if(!f)return false;
    f.seekg(0,ios::end); long long sz=f.tellg(); f.seekg(0);
    if(sz<0||sz>64LL*1024*1024) return false;
    string s((istreambuf_iterator<char>(f)),istreambuf_iterator<char>());
    size_t i=0,n=s.size();
    while(i<n){while(i<n&&isspace((unsigned char)s[i]))i++; if(i>=n)break; size_t j=i; while(j<n&&!isspace((unsigned char)s[j]))j++; tok.push_back(s.substr(i,j-i)); i=j;}
    return true;
}
static bool parseDouble(const string&s,double&v){
    if(s.empty())return false;
    char* end=nullptr; errno=0; v=strtod(s.c_str(),&end);
    if(end==s.c_str()||*end!=0) return false;
    if(!isfinite(v)) return false;
    return true;
}
static bool parseLL(const string&s,long long&v){
    if(s.empty())return false; size_t i=0;bool neg=false;
    if(s[0]=='+'||s[0]=='-'){neg=s[0]=='-';i=1;if(i==s.size())return false;}
    long long r=0; for(;i<s.size();i++){if(s[i]<'0'||s[i]>'9')return false;if(r>(LLONG_MAX-(s[i]-'0'))/10)return false;r=r*10+(s[i]-'0');}
    v=neg?-r:r;return true;
}
static double getS(long long n){
    if(n<=100) return ceil(sqrt((double)n));
    long long k=(n+3)/4;
    return 2.0*getS(k);
}
struct Sq{ double x,y,co,si,h; };
static bool overlapOK(const Sq&a,const Sq&b){
    double axes[4][2]={{a.co,a.si},{-a.si,a.co},{b.co,b.si},{-b.si,b.co}};
    double cx=a.x-b.x, cy=a.y-b.y;
    double best=1e100;
    for(auto&u:axes){
        double ux=u[0],uy=u[1];
        double ri=0.5*(fabs(a.co*ux+a.si*uy)+fabs(-a.si*ux+a.co*uy));
        double rj=0.5*(fabs(b.co*ux+b.si*uy)+fabs(-b.si*ux+b.co*uy));
        double d=fabs(cx*ux+cy*uy);
        double ov=ri+rj-d;
        if(ov<best) best=ov;
    }
    return best <= 1e-7;
}
static unsigned long long cellKey(long long x,long long y){
    unsigned long long h=(unsigned long long)x*0x9E3779B97F4A7C15ULL;
    h^=(unsigned long long)y*0xC2B2AE3D27D4EB4FULL;
    h^=h>>29; h*=0xBF58476D1CE4E5B9ULL; h^=h>>32; return h;
}
int main(int argc,char**argv){
    if(argc<4){cout<<"POINTS 0\n";return 0;}
    vector<string> in,out; if(!readAll(argv[1],in)||!readAll(argv[2],out)){cout<<"POINTS 0\n";return 0;}
    if(in.size()!=1){cout<<"POINTS 0\n";return 0;}
    long long n; if(!parseLL(in[0],n)||n<1||n>100000){cout<<"POINTS 0\n";return 0;}
    if((long long)out.size()!=1+3*n){cout<<"POINTS 0\n";return 0;}
    double L; if(!parseDouble(out[0],L)||L<=0){cout<<"POINTS 0\n";return 0;}
    if(L>1e12){ cout<<"POINTS 0\n"; return 0; }
    vector<Sq> sq(n);
    const double PI=acos(-1.0), EPS=1e-7;
    for(long long i=0;i<n;i++){
        double x,y,ang;
        if(!parseDouble(out[1+3*i],x)||!parseDouble(out[2+3*i],y)||!parseDouble(out[3+3*i],ang)){cout<<"POINTS 0\n";return 0;}
        if(ang < -1e-9 || ang >= 180.0){cout<<"POINTS 0\n";return 0;}
        double r=ang*PI/180.0;
        double co=cos(r),si=sin(r);
        double h=0.5*(fabs(co)+fabs(si));
        // containment with 1e-7 outward tolerance
        if(x-h < -EPS || x+h > L+EPS || y-h < -EPS || y+h > L+EPS){cout<<"POINTS 0\n";return 0;}
        sq[i]={x,y,co,si,h};
    }
    // grid-based non-overlap check
    const double CELL=2.0;
    unordered_map<unsigned long long, vector<int>> grid;
    grid.reserve((size_t)n*3+10);
    for(long long i=0;i<n;i++){
        long long x0=(long long)floor((sq[i].x-sq[i].h)/CELL);
        long long x1=(long long)floor((sq[i].x+sq[i].h)/CELL);
        long long y0=(long long)floor((sq[i].y-sq[i].h)/CELL);
        long long y1=(long long)floor((sq[i].y+sq[i].h)/CELL);
        for(long long x=x0;x<=x1;x++) for(long long y=y0;y<=y1;y++) grid[cellKey(x,y)].push_back((int)i);
    }
    long long checks=0;
    for(auto&kv:grid){
        auto&v=kv.second;
        size_t m=v.size();
        for(size_t a=0;a<m;a++) for(size_t b=a+1;b<m;b++){
            if(++checks>50000000LL){cout<<"POINTS 0\n";return 0;}
            if(!overlapOK(sq[v[a]],sq[v[b]])){cout<<"POINTS 0\n";return 0;}
        }
    }
    long long root=(long long)llround(sqrt((double)n));
    bool perfect=false;
    if(root*root==n) perfect=true;
    double P;
    if(perfect){
        double target=sqrt((double)n);
        P=(L<=target+1e-12)?100.0:0.0;
    } else {
        double s=getS(n);
        double Lv=60.0*s/L;
        if(Lv<=60.0) P=max(0.0,Lv);
        else P=min(100.0,60.0+log(s/L));
    }
    if(!isfinite(P))P=0; P=max(0.0,min(100.0,P));
    cout<<"POINTS "<<setprecision(12)<<P<<"\n";
}
