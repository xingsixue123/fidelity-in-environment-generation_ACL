#include <bits/stdc++.h>
using namespace std;
struct Pt{double x,y;};
int main(int argc,char**argv){
    if(argc<3){ printf("POINTS 0\n"); return 0; }
    ifstream in(argv[1]);
    long long n;
    if(!(in>>n) || n<0){ printf("POINTS 0\n"); return 0; }
    ifstream out(argv[2]);
    double L;
    if(!(out>>L) || !isfinite(L)){ printf("POINTS 0\n"); return 0; }
    vector<double> X(n),Y(n),A(n);
    for(long long i=0;i<n;i++){
        if(!(out>>X[i]>>Y[i]>>A[i])){ printf("POINTS 0\n"); return 0; }
        if(!isfinite(X[i])||!isfinite(Y[i])||!isfinite(A[i])){ printf("POINTS 0\n"); return 0; }
        if(A[i]<0.0 || A[i]>=180.0){ printf("POINTS 0\n"); return 0; }
    }
    string extra;
    if(out>>extra){ printf("POINTS 0\n"); return 0; }
    const double EPS=1e-7;
    vector<array<Pt,4>> C(n);
    double PI=acos(-1.0);
    for(long long i=0;i<n;i++){
        double rad=A[i]*PI/180.0;
        double co=cos(rad), si=sin(rad);
        double dx[4]={-0.5,0.5,0.5,-0.5};
        double dy[4]={-0.5,-0.5,0.5,0.5};
        for(int k=0;k<4;k++){
            double ux=dx[k]*co-dy[k]*si;
            double uy=dx[k]*si+dy[k]*co;
            C[i][k]={X[i]+ux, Y[i]+uy};
        }
        for(int k=0;k<4;k++){
            double px=C[i][k].x, py=C[i][k].y;
            double viol=max({0.0, -px, px-L, -py, py-L});
            if(viol > EPS + 1e-10){ printf("POINTS 0\n"); return 0; }
        }
    }
    // SAT pair test, accelerated with a uniform spatial hash on AABBs
    auto separatedPair = [&](long long i, long long j)->bool{
        double radi=A[i]*PI/180.0;
        double axes1[2][2]={{cos(radi),sin(radi)},{-sin(radi),cos(radi)}};
        double radj=A[j]*PI/180.0;
        double axes2[2][2]={{cos(radj),sin(radj)},{-sin(radj),cos(radj)}};
        for(int ax=0; ax<4; ax++){
            double axx,axy;
            if(ax<2){ axx=axes1[ax][0]; axy=axes1[ax][1]; }
            else { axx=axes2[ax-2][0]; axy=axes2[ax-2][1]; }
            double mn1=1e300,mx1=-1e300,mn2=1e300,mx2=-1e300;
            for(int k=0;k<4;k++){
                double p=C[i][k].x*axx+C[i][k].y*axy;
                mn1=min(mn1,p); mx1=max(mx1,p);
            }
            for(int k=0;k<4;k++){
                double p=C[j][k].x*axx+C[j][k].y*axy;
                mn2=min(mn2,p); mx2=max(mx2,p);
            }
            double overlap=min(mx1,mx2)-max(mn1,mn2);
            if(overlap <= EPS + 1e-10) return true;
        }
        return false;
    };
    vector<double> bx0(n),bx1(n),by0(n),by1(n);
    for(long long i=0;i<n;i++){
        double x0=1e300,x1=-1e300,y0=1e300,y1=-1e300;
        for(int k=0;k<4;k++){ x0=min(x0,C[i][k].x); x1=max(x1,C[i][k].x); y0=min(y0,C[i][k].y); y1=max(y1,C[i][k].y); }
        bx0[i]=x0; bx1[i]=x1; by0[i]=y0; by1[i]=y1;
    }
    if(n<=3000){
        for(long long i=0;i<n;i++)
            for(long long j=i+1;j<n;j++)
                if(!separatedPair(i,j)){ printf("POINTS 0\n"); return 0; }
    } else {
        const double CELL=2.0;
        struct PairHash{
            size_t operator()(const pair<long long,long long>&p) const noexcept{
                unsigned long long a=(unsigned long long)p.first, b=(unsigned long long)p.second;
                a ^= b + 0x9e3779b97f4a7c15ULL + (a<<6) + (a>>2);
                b ^= a + 0x9e3779b97f4a7c15ULL + (b<<6) + (b>>2);
                return (size_t)(a ^ (b>>1));
            }
        };
        unordered_map<pair<long long,long long>, vector<int>, PairHash> mp;
        mp.reserve((size_t)n*2+10);
        auto cellOf=[&](double v)->long long{
            long double q=floorl((long double)v/CELL);
            if(q>9e18L) return (long long)9e18L;
            if(q<-9e18L) return (long long)-9e18L;
            return (long long)q;
        };
        for(long long i=0;i<n;i++){
            long long cx0=cellOf(bx0[i]), cx1=cellOf(bx1[i]);
            long long cy0=cellOf(by0[i]), cy1=cellOf(by1[i]);
            if(cx1-cx0>8) cx1=cx0+8;
            if(cy1-cy0>8) cy1=cy0+8;
            for(long long cx=cx0;cx<=cx1;cx++){
                for(long long cy=cy0;cy<=cy1;cy++){
                    auto it=mp.find({cx,cy});
                    if(it!=mp.end()){
                        for(int j: it->second){
                            if(!separatedPair(i,j)){ printf("POINTS 0\n"); return 0; }
                        }
                    }
                }
            }
            for(long long cx=cx0;cx<=cx1;cx++)
                for(long long cy=cy0;cy<=cy1;cy++)
                    mp[{cx,cy}].push_back((int)i);
        }
    }
    // score
    long long r=(long long)llround(sqrt((double)n));
    bool square=false;
    for(long long k=max(0LL,r-3);k<=r+3;k++) if(k*k==n) square=true;
    double P;
    if(n>0 && square){
        double target=sqrt((double)n);
        P = (L <= target + 1e-12) ? 100.0 : 0.0;
    } else {
        double s=0;
        if(argc>=4){
            ifstream rf(argv[3]);
            if(!(rf>>s)) s=0;
        }
        if(!(s>0)) s=ceil(sqrt((double)max(1LL,n)));
        if(L<=0){ P=100.0; }
        else {
            double Lscore=60.0*s/L;
            if(Lscore<=60.0) P=Lscore;
            else { double r2=s/L; P=min(100.0,60.0+log(r2)); }
        }
    }
    if(P<0)P=0;
    if(P>100)P=100;
    printf("POINTS %.12f\n",P);
    return 0;
}
