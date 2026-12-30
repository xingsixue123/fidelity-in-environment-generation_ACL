#include "common.h"
int main(int argc,char** argv) { return checked_main(argc,argv,[](Reader& in,Reader& out,const char* path) -> long double {
    int n=in.integer(2,1000000);
    vector<array<double,3>> p(n);
    double wall=0.5;
    for(auto& a:p) for(double& x:a) {
        x=out.real(); require(x>=-1e-12 && x<=1+1e-12);
        wall=min(wall,min(x,1-x));
    }
    out.finish();
    double dsq=3.;
    // The supplied cases have n <= 4096. A kd-tree fallback also handles
    // larger inputs without comparing every pair of distant points.
    if(n<=10000) {
        for(int i=0;i<n;++i) for(int j=0;j<i;++j) {
            double dx=p[i][0]-p[j][0],dy=p[i][1]-p[j][1],dz=p[i][2]-p[j][2];
            dsq=min(dsq,dx*dx+dy*dy+dz*dz);
        }
    } else {
        // Exact balanced kd-tree nearest-neighbor queries.
        struct Node { int l=-1,r=-1; array<double,3> p,lo,hi; };
        vector<Node> nodes; nodes.reserve(n);
        function<int(int,int,int)> build=[&](int l,int r,int dep) -> int {
            if(l==r)return -1;
            int mid=(l+r)/2, axis=dep%3;
            nth_element(p.begin()+l,p.begin()+mid,p.begin()+r,[&](auto& a,auto& b){return a[axis]<b[axis];});
            int id=nodes.size(); nodes.push_back({}); nodes[id].p=nodes[id].lo=nodes[id].hi=p[mid];
            int a=build(l,mid,dep+1),b=build(mid+1,r,dep+1);
            nodes[id].l=a;nodes[id].r=b;
            for(int ch:{a,b}) if(ch>=0) for(int d=0;d<3;++d) {
                nodes[id].lo[d]=min(nodes[id].lo[d],nodes[ch].lo[d]);
                nodes[id].hi[d]=max(nodes[id].hi[d],nodes[ch].hi[d]);
            }
            return id;
        };
        int root=build(0,n,0);
        function<void(int,int)> query=[&](int id,int self) {
            if(id<0 || dsq==0)return;
            auto& a=nodes[id];auto& q=nodes[self].p;
            double bound=0;for(int d=0;d<3;++d) {double z=max({a.lo[d]-q[d],q[d]-a.hi[d],0.});bound+=z*z;}
            if(bound>=dsq)return;
            if(id!=self) {double z=0;for(int d=0;d<3;++d)z+=(q[d]-a.p[d])*(q[d]-a.p[d]);dsq=min(dsq,z);}
            query(a.l,self);query(a.r,self);
        };
        for(int i=0;i<n && dsq>0;++i)query(root,i);
    }
    double rho=max(0.,min(wall,0.5*sqrt(dsq)));
    Reader ref(path);double b=ref.real(),r=ref.real();require(b>=0 && r>0);ref.finish();
    if(r<=b+1e-15)return rho+1e-18>=r ? 60 : 0;
    double low=60*max(0.,(rho-b)/(r-b));
    return low<=60 ? low : upper_score((long double)rho/r);
}); }
