#include "common.hpp"

double check(Reader& in,Reader& out,Reader& ref) {
    int n=in.bounded(2,1000000); vector<array<double,3>> a(n); double rho=.5;
    for(auto& p:a) for(double& v:p) { v=out.real(); require(v>=-1e-12 && v<=1+1e-12); rho=min({rho,v,1-v}); }
    out.eof();
    // Official tests have n<=4096. A balanced k-d tree also handles the general input bound.
    vector<int> idx(n); iota(idx.begin(),idx.end(),0);
    struct Node { int id,left=-1,right=-1,axis; }; vector<Node> tree; tree.reserve(n);
    function<int(int,int,int)> build=[&](int l,int r,int axis)->int {
        if(l>=r) return -1;
        int mid=(l+r)/2;
        nth_element(idx.begin()+l,idx.begin()+mid,idx.begin()+r,[&](int i,int j){return a[i][axis]<a[j][axis];});
        int t=tree.size();tree.push_back({idx[mid],-1,-1,axis});
        int left=build(l,mid,(axis+1)%3),right=build(mid+1,r,(axis+1)%3);tree[t].left=left;tree[t].right=right;return t;
    };
    if(n<=4096) {
        double ds=numeric_limits<double>::infinity();
        for(int i=0;i<n;i++) for(int j=0;j<i;j++) { double x=a[i][0]-a[j][0],y=a[i][1]-a[j][1],z=a[i][2]-a[j][2]; ds=min(ds,x*x+y*y+z*z); }
        rho=min(rho,sqrt(ds)*.5);
    } else if(rho>0) {
        int root=build(0,n,0); double best=4*rho*rho;
        function<void(int,int)> query=[&](int t,int i) {
            if(t<0 || best==0) return;
            auto q=tree[t]; double d=a[i][q.axis]-a[q.id][q.axis];
            if(i!=q.id) {double x=a[i][0]-a[q.id][0],y=a[i][1]-a[q.id][1],z=a[i][2]-a[q.id][2];best=min(best,x*x+y*y+z*z);}
            query(d<0?q.left:q.right,i); if(d*d<best)query(d<0?q.right:q.left,i);
        };
        for(int i=0;i<n && best>0;i++)query(root,i);
        rho=min(rho,sqrt(best)*.5);
    }
    double B=ref.real(),R=ref.real();require(B>=0 && R>0);
    if(R<=B+1e-15) return rho+1e-18>=R?60:0;
    double low=60*max(0.0,(rho-B)/(R-B)); return low<=60?low:min(100.0,60+log(rho/R));
}
