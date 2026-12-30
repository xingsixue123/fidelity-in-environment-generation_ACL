#include <bits/stdc++.h>
using namespace std;
struct Sq { double x,y,a,ux,uy,vx,vy,hx,hy; };
static inline long long cellKey(long long ix,long long iy){ return ix*1000003LL + iy; }
static inline bool overlapBad(const Sq&A,const Sq&B){
    // returns true if interiors overlap by more than 1e-7
    double dx=B.x-A.x, dy=B.y-A.y;
    double axes[4][2]={{A.ux,A.uy},{A.vx,A.vy},{B.ux,B.uy},{B.vx,B.vy}};
    double mn=1e100;
    for(int k=0;k<4;k++){
        double nx=axes[k][0], ny=axes[k][1];
        double rA=0.5*(fabs(A.ux*nx+A.uy*ny)+fabs(A.vx*nx+A.vy*ny));
        double rB=0.5*(fabs(B.ux*nx+B.uy*ny)+fabs(B.vx*nx+B.vy*ny));
        double proj=fabs(dx*nx+dy*ny);
        double ov=rA+rB-proj;
        if(ov<mn) mn=ov;
    }
    return mn > 1e-7 + 1e-12;
}
int main(int argc,char**argv){
    ios::sync_with_stdio(false); cin.tie(nullptr);
    if(argc<3){cout<<"POINTS 0\n";return 0;}
    ifstream fin(argv[1]);
    long long n; if(!(fin>>n) || n<1){cout<<"POINTS 0\n";return 0;}
    ifstream fout(argv[2]);
    double L;
    if(!(fout>>L) || !isfinite(L) || L<=0.0){cout<<"POINTS 0\n";return 0;}
    if(L>1e9){ // effectively zero score; do not attempt huge geometry
        cout<<"POINTS 0\n";return 0;
    }
    vector<Sq> s(n);
    const double PI=acos(-1.0);
    for(long long i=0;i<n;i++){
        double x,y,a;
        if(!(fout>>x>>y>>a)){cout<<"POINTS 0\n";return 0;}
        if(!isfinite(x)||!isfinite(y)||!isfinite(a)){cout<<"POINTS 0\n";return 0;}
        if(a < -1e-12 || a >= 180.0){cout<<"POINTS 0\n";return 0;}
        // clamp tiny negative angles
        if(a<0) a=0;
        double rad=a*PI/180.0;
        double c=cos(rad), si=sin(rad);
        s[i].x=x; s[i].y=y; s[i].a=a;
        s[i].ux=c; s[i].uy=si; s[i].vx=-si; s[i].vy=c;
        s[i].hx=0.5*(fabs(c)+fabs(si));
        s[i].hy=s[i].hx;
    }
    string extra; if(fout>>extra){cout<<"POINTS 0\n";return 0;}
    const double EPS=1e-7;
    for(long long i=0;i<n;i++){
        double cx[4],cy[4];
        for(int sx=-1;sx<=1;sx+=2) for(int sy=-1;sy<=1;sy+=2){
            int idx=(sx==-1?0:1)*2+(sy==-1?0:1);
            cx[idx]=s[i].x + sx*0.5*s[i].ux + sy*0.5*s[i].vx;
            cy[idx]=s[i].y + sx*0.5*s[i].uy + sy*0.5*s[i].vy;
        }
        for(int q=0;q<4;q++){
            double vx=cx[q], vy=cy[q];
            double viol=0;
            if(vx<0) viol=max(viol,-vx); if(vx>L) viol=max(viol,vx-L);
            if(vy<0) viol=max(viol,-vy); if(vy>L) viol=max(viol,vy-L);
            if(viol>EPS+1e-12){cout<<"POINTS 0\n";return 0;}
        }
    }
    // uniform grid, cell size 1
    const double CELL=1.0;
    unordered_map<long long, vector<int>> grid;
    grid.reserve((size_t)n*4+10);
    vector<int> seen(n,-1);
    for(int i=0;i<(int)n;i++){
        long long ix0=(long long)floor((s[i].x - s[i].hx)/CELL);
        long long ix1=(long long)floor((s[i].x + s[i].hx)/CELL);
        long long iy0=(long long)floor((s[i].y - s[i].hy)/CELL);
        long long iy1=(long long)floor((s[i].y + s[i].hy)/CELL);
        if(ix1-ix0 > 100 || iy1-iy0 > 100){ cout<<"POINTS 0\n"; return 0; }
        for(long long ix=ix0; ix<=ix1; ix++){
            for(long long iy=iy0; iy<=iy1; iy++){
                long long key=cellKey(ix,iy);
                auto it=grid.find(key);
                if(it!=grid.end()){
                    for(int j: it->second){
                        if(seen[j]==i) continue;
                        seen[j]=i;
                        if(overlapBad(s[i],s[j])){cout<<"POINTS 0\n";return 0;}
                        if(overlapBad(s[j],s[i])){cout<<"POINTS 0\n";return 0;}
                    }
                }
            }
        }
        for(long long ix=ix0; ix<=ix1; ix++)
            for(long long iy=iy0; iy<=iy1; iy++)
                grid[cellKey(ix,iy)].push_back(i);
    }
    long long r=(long long)llround(sqrt((long double)n));
    if(r*r==n){
        double target=sqrt((double)n);
        double P=(L <= target + 1e-12)?100.0:0.0;
        cout<<setprecision(12)<<"POINTS "<<P<<"\n";
        return 0;
    }
    double sn=0;
    if(argc>=4){ ifstream fr(argv[3]); fr>>sn; }
    if(!(sn>0)){cout<<"POINTS 0\n";return 0;}
    double Lx=60.0*sn/L;
    double P;
    if(Lx<=60.0) P=Lx;
    else P=min(100.0,60.0+log(sn/L));
    if(!isfinite(P)) P=0;
    P=max(0.0,min(100.0,P));
    cout<<setprecision(12)<<"POINTS "<<P<<"\n";
    return 0;
}
