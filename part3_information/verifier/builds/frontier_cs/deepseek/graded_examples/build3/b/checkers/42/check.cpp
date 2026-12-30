#include <bits/stdc++.h>
using namespace std;
struct Sq{ double x,y,a; double ux,uy,vx,vy; };
static const double EPS=1e-7;
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    ios::sync_with_stdio(false); cin.tie(nullptr);
    ifstream fin(argv[1]); long long n; if(!(fin>>n) || n<1){printf("POINTS 0\n");return 0;}
    ifstream fo(argv[2]);
    double L; if(!(fo>>L) || !isfinite(L)){printf("POINTS 0\n");return 0;}
    if(L<0.0 || L>1e9){printf("POINTS 0\n");return 0;}
    vector<Sq> s(n);
    for(long long i=0;i<n;i++){
        double x,y,a; if(!(fo>>x>>y>>a)){printf("POINTS 0\n");return 0;}
        if(!isfinite(x)||!isfinite(y)||!isfinite(a)){printf("POINTS 0\n");return 0;}
        if(a<0.0 || a>=180.0){printf("POINTS 0\n");return 0;}
        double rad=a*M_PI/180.0;
        double cs=cos(rad), sn=sin(rad);
        s[i]={x,y,a,0.5*cs,0.5*sn,-0.5*sn,0.5*cs};
    }
    string extra; if(fo>>extra){printf("POINTS 0\n");return 0;}
    // containment
    for(long long i=0;i<n;i++){
        double x=s[i].x,y=s[i].y;
        double px[4]={x+s[i].ux+s[i].vx, x+s[i].ux-s[i].vx, x-s[i].ux+s[i].vx, x-s[i].ux-s[i].vx};
        double py[4]={y+s[i].uy+s[i].vy, y+s[i].uy-s[i].vy, y-s[i].uy+s[i].vy, y-s[i].uy-s[i].vy};
        double viol=0;
        for(int k=0;k<4;k++){
            viol=max(viol, -px[k]);
            viol=max(viol, px[k]-L);
            viol=max(viol, -py[k]);
            viol=max(viol, py[k]-L);
        }
        if(viol>EPS){printf("POINTS 0\n");return 0;}
    }
    // spatial hash
    const double CELL=2.0;
    unordered_map<long long, vector<int>> mp;
    mp.reserve((size_t)n*3+16);
    auto cellKey=[](long long cx,long long cy)->long long{
        return (long long)(((unsigned long long)cx<<32) ^ ((unsigned long long)cy & 0xffffffffULL));
    };
    vector<int> stamp(n,-1);
    auto disjoint=[&](int i,int j)->bool{
        double dx=s[j].x-s[i].x, dy=s[j].y-s[i].y;
        double axes[4][2]={{s[i].ux,s[i].uy},{s[i].vx,s[i].vy},{s[j].ux,s[j].uy},{s[j].vx,s[j].vy}};
        for(int k=0;k<4;k++){
            double ax=axes[k][0], ay=axes[k][1];
            double proj=fabs(dx*ax+dy*ay);
            double ri=fabs(s[i].ux*ax+s[i].uy*ay)+fabs(s[i].vx*ax+s[i].vy*ay);
            double rj=fabs(s[j].ux*ax+s[j].uy*ay)+fabs(s[j].vx*ax+s[j].vy*ay);
            if(2.0*(proj-ri-rj) >= -EPS-1e-12) return true;
        }
        return false;
    };
    for(int i=0;i<(int)n;i++){
        double minx=1e100,maxx=-1e100,miny=1e100,maxy=-1e100;
        double x=s[i].x,y=s[i].y;
        double px[4]={x+s[i].ux+s[i].vx, x+s[i].ux-s[i].vx, x-s[i].ux+s[i].vx, x-s[i].ux-s[i].vx};
        double py[4]={y+s[i].uy+s[i].vy, y+s[i].uy-s[i].vy, y-s[i].uy+s[i].vy, y-s[i].uy-s[i].vy};
        for(int k=0;k<4;k++){minx=min(minx,px[k]);maxx=max(maxx,px[k]);miny=min(miny,py[k]);maxy=max(maxy,py[k]);}
        long long cx0=(long long)floor((minx-EPS)/CELL), cx1=(long long)floor((maxx+EPS)/CELL);
        long long cy0=(long long)floor((miny-EPS)/CELL), cy1=(long long)floor((maxy+EPS)/CELL);
        for(long long cx=cx0;cx<=cx1;cx++){
            for(long long cy=cy0;cy<=cy1;cy++){
                long long key=cellKey(cx,cy);
                auto it=mp.find(key);
                if(it==mp.end()) continue;
                for(int j: it->second){
                    if(stamp[j]==i) continue;
                    stamp[j]=i;
                    if(!disjoint(i,j)){printf("POINTS 0\n");return 0;}
                }
            }
        }
        // also check neighboring cells to be robust at cell boundaries
        for(long long cx=cx0-1;cx<=cx1+1;cx++){
            for(long long cy=cy0-1;cy<=cy1+1;cy++){
                long long key=cellKey(cx,cy);
                auto it=mp.find(key);
                if(it==mp.end()) continue;
                for(int j: it->second){
                    if(stamp[j]==i) continue;
                    stamp[j]=i;
                    if(!disjoint(i,j)){printf("POINTS 0\n");return 0;}
                }
            }
        }
        for(long long cx=cx0;cx<=cx1;cx++) for(long long cy=cy0;cy<=cy1;cy++) mp[cellKey(cx,cy)].push_back(i);
    }
    // score
    long long r=(long long)llround(sqrt((double)n));
    if(r*r==n){
        double target=sqrt((double)n);
        double P=(L<=target+1e-12)?100.0:0.0;
        printf("POINTS %.10f\n",P);
        return 0;
    }
    double sn=0;
    { ifstream rf(argv[3]); double v; if(rf>>v && isfinite(v) && v>0) sn=v; }
    if(sn<=0){ sn=ceil(sqrt((double)n)); }
    double P;
    double Lc=60.0*sn/L;
    if(Lc<=60.0) P=Lc;
    else { double rr=sn/L; P=min(100.0,60.0+log(rr)); }
    if(P<0)P=0; if(P>100)P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
