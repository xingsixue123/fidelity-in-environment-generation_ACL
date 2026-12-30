#include "../common.hpp"
int main(int argc,char**argv){
    if(argc!=4){points(0);return 0;}
    ifstream in(argv[1]),ref(argv[3]);int n,m;in>>n;
    vector<int>a(n);for(auto&v:a)in>>v;
    in>>m;long long B,H;if(!(ref>>B>>H)||B<=H||H<0){points(0);return 0;}
    Reader out(argv[2]);long long rr;if(!out.integer(rr)||rr<0||rr>m){points(0);return 0;}
    int R=rr;long long dist=0;
    for(int k=0,x,y;k<R;k++){long long u,v;in>>x>>y;
        if(!out.integer(u)||!out.integer(v)||u<0||v<0||u>=n||v>=n){points(0);return 0;}
        swap(a[x],a[y]);swap(a[u],a[v]);dist+=llabs(u-v);
    }
    long long claimed;if(!out.integer(claimed)||!out.done()){points(0);return 0;}
    for(int i=0;i<n;i++)if(a[i]!=i){points(0);return 0;}
    long long V=dist*R;if(claimed!=V){points(0);return 0;}
    double low=60.0*max(0.0,(double)(B-V)/(B-H));
    points(minscore(V,H,low));
}
