#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    string data;
    size_t pos = 0;
    bool bad = false;
    explicit Scanner(const string &s) : data(s) {}
    bool real(double &v) {
        while (pos < data.size() && isspace((unsigned char)data[pos])) ++pos;
        if (pos == data.size()) return false;
        size_t start = pos;
        while (pos < data.size() && !isspace((unsigned char)data[pos])) ++pos;
        if (pos - start > 1000 || pos - start > 900) { bad = true; return false; }
        string s = data.substr(start, pos - start);
        char *end = nullptr;
        errno = 0;
        v = strtod(s.c_str(), &end);
        return !errno && end == s.c_str() + s.size() && isfinite(v);
    }
    bool empty() {
        double v;
        return !real(v) && !bad;
    }
};

struct Square {
    double x, y;
    array<array<double, 2>, 4> p;
};

static double cross(const array<double,2> &a, const array<double,2> &b,
                    const array<double,2> &c) {
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
}

static double segment_distance(const array<double,2> &a, const array<double,2> &b,
                               const array<double,2> &c, const array<double,2> &d) {
    auto point_segment = [](const array<double,2> &p, const array<double,2> &u,
                            const array<double,2> &v) {
        double dx=v[0]-u[0], dy=v[1]-u[1];
        double t=((p[0]-u[0])*dx+(p[1]-u[1])*dy)/(dx*dx+dy*dy);
        t=max(0.0,min(1.0,t));
        return hypot(p[0]-u[0]-t*dx,p[1]-u[1]-t*dy);
    };
    double c1=cross(a,b,c), c2=cross(a,b,d), c3=cross(c,d,a), c4=cross(c,d,b);
    if (((c1<0&&c2>0)||(c1>0&&c2<0)) && ((c3<0&&c4>0)||(c3>0&&c4<0))) return 0.0;
    return min({point_segment(a,c,d),point_segment(b,c,d),point_segment(c,a,b),point_segment(d,a,b)});
}

static double boundary_distance(const Square &a, const Square &b) {
    double result = numeric_limits<double>::infinity();
    for (int i=0;i<4;++i) for (int j=0;j<4;++j)
        result=min(result,segment_distance(a.p[i],a.p[(i+1)%4],b.p[j],b.p[(j+1)%4]));
    bool interiors_overlap=true;
    double penetration=numeric_limits<double>::infinity();
    for (auto which : {0,1}) {
        const Square &s=which?b:a, &t=which?a:b;
        for (int i=0;i<4;++i) {
            double slo=0,shi=0,tlo=0,thi=0;
            double nx=s.p[(i+1)%4][0]-s.p[i][0], ny=s.p[(i+1)%4][1]-s.p[i][1];
            double length=hypot(nx,ny);nx/=length;ny/=length;
            for (int j=0;j<4;++j) {
                double sv=nx*s.p[j][0]+ny*s.p[j][1];
                double tv=nx*t.p[j][0]+ny*t.p[j][1];
                if(!j){slo=shi=sv;tlo=thi=tv;}
                else{slo=min(slo,sv);shi=max(shi,sv);tlo=min(tlo,tv);thi=max(thi,tv);}
            }
            double overlap=min(shi,thi)-max(slo,tlo);
            penetration=min(penetration,overlap);
            if(overlap<=0)interiors_overlap=false;
        }
    }
    return interiors_overlap ? -penetration : result;
}

int main(int argc,char **argv) {
    try {
        if (argc!=4) throw 1;
        ifstream in(argv[1]); long long n;
        if (!(in>>n)||n<1||n>100000) throw 1;
        double reference=0;
        long long root=llround(sqrt((long double)n));
        bool perfect=(root*root==n);
        if (!perfect) {
            ifstream ref(argv[3]); if (!(ref>>reference)||!isfinite(reference)||reference<=0) throw 1;
        }
        ifstream file(argv[2],ios::binary|ios::ate);
        if (!file||file.tellg()<0||file.tellg()>16000000) throw 1;
        string data((size_t)file.tellg(),'\0'); file.seekg(0); file.read(data.data(),data.size());
        Scanner sc(data); double L;
        if (!sc.real(L)||L<=0) throw 1;
        vector<Square> squares(n);
        constexpr double eps=1e-7, pi=acos(-1.0);
        for (long long i=0;i<n;++i) {
            double angle;
            if (!sc.real(squares[i].x)||!sc.real(squares[i].y)||!sc.real(angle)||angle<0||angle>=180) throw 1;
            double c=cos(angle*pi/180),s=sin(angle*pi/180);
            int z=0;
            for (auto delta : {pair<int,int>{-1,-1},{1,-1},{1,1},{-1,1}}) {
                int dx=delta.first,dy=delta.second;
                double px=.5*dx*c-.5*dy*s, py=.5*dx*s+.5*dy*c;
                squares[i].p[z++]={squares[i].x+px,squares[i].y+py};
            }
            for (auto &p:squares[i].p)
                if (p[0] < -eps || p[1] < -eps || p[0] > L+eps || p[1] > L+eps) throw 1;
        }
        if (sc.bad||!sc.empty()) throw 1;
        vector<long long> order(n);
        iota(order.begin(),order.end(),0);
        sort(order.begin(),order.end(),[&](long long i,long long j){
            return squares[i].x<squares[j].x || (squares[i].x==squares[j].x&&i<j);
        });
        set<pair<double,long long>> active;
        size_t remove_at=0;
        double reach=sqrt(2.0)+2*eps;
        for (long long id : order) {
            while (remove_at<order.size() && squares[order[remove_at]].x < squares[id].x-reach) {
                long long old=order[remove_at++];
                active.erase({squares[old].y,old});
            }
            auto it=active.lower_bound({squares[id].y-reach,-1});
            for (;it!=active.end()&&it->first<=squares[id].y+reach;++it)
                if (boundary_distance(squares[id],squares[it->second]) < -eps) throw 1;
            active.insert({squares[id].y,id});
        }
        double points;
        if (perfect) points=(L<=sqrt((double)n)+1e-12)?100:0;
        else {
            double low=60*reference/L;
            points=low<=60?low:min(100.0,60+log(reference/L));
        }
        cout<<setprecision(12)<<"POINTS "<<points<<'\n';
    } catch (...) { cout<<"POINTS 0\n"; }
}
