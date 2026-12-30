#include <bits/stdc++.h>
using namespace std;

static string slurp(const char* path, bool &truncated) {
    truncated = false;
    FILE* f = fopen(path, "rb");
    if (!f) return string();
    const size_t CAP = 128ull << 20;
    string s; s.reserve(1 << 20);
    char buf[1 << 16];
    size_t total = 0;
    while (total < CAP) {
        size_t want = min(sizeof(buf), CAP - total);
        size_t n = fread(buf, 1, want, f);
        if (n == 0) break;
        s.append(buf, n); total += n;
    }
    if (total == CAP) { char c; if (fread(&c,1,1,f)==1) truncated = true; }
    fclose(f);
    return s;
}
struct Tok {
    const string &s; size_t i = 0;
    Tok(const string &str):s(str){}
    bool next(string &out){
        while(i<s.size() && isspace((unsigned char)s[i])) ++i;
        if(i>=s.size()) return false;
        size_t j=i; while(j<s.size() && !isspace((unsigned char)s[j])) ++j;
        out.assign(s,i,j-i); i=j; return true;
    }
};
static bool parseDouble(const string &t,double &v){
    if(t.empty()) return false;
    errno=0; char* e=nullptr; double x=strtod(t.c_str(),&e);
    if(errno || e!=t.c_str()+t.size() || !isfinite(x)) return false;
    v=x; return true;
}

struct Sq { double x,y,c,s; };
static inline double projRadius(const Sq&q,double ax,double ay){
    // half-size 0.5; edge unit vectors (c,s) and (-s,c)
    return 0.5*(fabs(q.c*ax+q.s*ay)+fabs(-q.s*ax+q.c*ay));
}
static inline bool disjointPair(const Sq&a,const Sq&b,double eps){
    double dx=b.x-a.x, dy=b.y-a.y;
    if (dx==0 && dy==0) return false;
    double best = 1e100;
    double axes[4][2] = {{a.c,a.s},{-a.s,a.c},{b.c,b.s},{-b.s,b.c}};
    for(int k=0;k<4;k++){
        double ax=axes[k][0], ay=axes[k][1];
        double dist=fabs(dx*ax+dy*ay);
        double ov=projRadius(a,ax,ay)+projRadius(b,ax,ay)-dist;
        if(ov<best) best=ov;
        if(best<=eps) return true;
    }
    return best<=eps;
}
struct PairHash {
    size_t operator()(const pair<long long,long long>&p) const noexcept {
        uint64_t a=(uint64_t)p.first, b=(uint64_t)p.second;
        return (size_t)(a*0x9E3779B97F4A7C15ULL ^ (b+0x9E3779B97F4A7C15ULL+(a<<6)+(a>>2)));
    }
};

int main(int argc,char**argv){
    if(argc<3){ printf("POINTS 0\n"); return 0; }
    ifstream in(argv[1]);
    long long n; if(!(in>>n) || n<1){ printf("POINTS 0\n"); return 0; }

    bool trunc=false; string data=slurp(argv[2],trunc);
    if(trunc || data.empty()){ printf("POINTS 0\n"); return 0; }
    Tok tk(data); string t; double L;
    if(!tk.next(t)||!parseDouble(t,L)||L<=0||L>1e12){ printf("POINTS 0\n"); return 0; }

    vector<Sq> a; a.reserve((size_t)min<long long>(n,200000));
    const double PI=acos(-1.0), EPS=1e-7;
    for(long long i=0;i<n;i++){
        double x,y,ang;
        if(!tk.next(t)||!parseDouble(t,x)){ printf("POINTS 0\n"); return 0; }
        if(!tk.next(t)||!parseDouble(t,y)){ printf("POINTS 0\n"); return 0; }
        if(!tk.next(t)||!parseDouble(t,ang)){ printf("POINTS 0\n"); return 0; }
        if(ang < -1e-9 || ang >= 180.0 + 1e-9) { printf("POINTS 0\n"); return 0; }
        double r=ang*PI/180.0;
        Sq q; q.x=x; q.y=y; q.c=cos(r); q.s=sin(r);
        double hx=projRadius(q,1,0), hy=projRadius(q,0,1);
        if(x-hx < -EPS || x+hx > L+EPS || y-hy < -EPS || y+hy > L+EPS){ printf("POINTS 0\n"); return 0; }
        a.push_back(q);
    }
    if(tk.next(t)){ printf("POINTS 0\n"); return 0; }

    // Spatial hashing.  Any two unit squares whose interiors intersect have
    // center distance < sqrt(2); cell side 1.5 therefore only needs a 3x3 scan.
    const double CELL=1.5;
    unordered_map<pair<long long,long long>, vector<int>, PairHash> grid;
    grid.reserve((size_t)min<long long>(n,200000)*2+10);
    for(int i=0;i<(int)a.size();i++){
        long long cx=(long long)floor(a[i].x/CELL+1e-12);
        long long cy=(long long)floor(a[i].y/CELL+1e-12);
        for(long long dx=-1;dx<=1;dx++) for(long long dy=-1;dy<=1;dy++){
            auto it=grid.find({cx+dx,cy+dy});
            if(it==grid.end()) continue;
            for(int j: it->second){
                double ddx=a[i].x-a[j].x, ddy=a[i].y-a[j].y;
                if(ddx*ddx+ddy*ddy > 2.0 + 1e-9) continue;
                if(!disjointPair(a[i],a[j],EPS)){ printf("POINTS 0\n"); return 0; }
            }
        }
        grid[{cx,cy}].push_back(i);
    }

    double P=0;
    long long root=(long long)llround(sqrt((double)n));
    if(root*root==n){
        double target=sqrt((double)n);
        P = (L <= target + 1e-12) ? 100.0 : 0.0;
    } else {
        // reference file: single number s(n)
        double s=0;
        if(argc>=4){
            FILE* rf=fopen(argv[3],"rb");
            if(rf){ if(fscanf(rf,"%lf",&s)!=1) s=0; fclose(rf); }
        }
        if(!(s>0) || !isfinite(s)){ printf("POINTS 0\n"); return 0; }
        double low=60.0*s/L;
        if(low<=60.0) P=low;
        else {
            double r=s/L;
            P=min(100.0,60.0+log(r));
        }
    }
    P=min(100.0,max(0.0,P));
    printf("POINTS %.12f\n",P);
    return 0;
}
