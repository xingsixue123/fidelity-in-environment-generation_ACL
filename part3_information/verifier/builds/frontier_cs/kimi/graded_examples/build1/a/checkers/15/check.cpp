#include <bits/stdc++.h>
using namespace std;
int main(int argc, char **argv) {
    auto finish=[](double p){cout<<fixed<<setprecision(6)<<"POINTS "<<max(0.0,min(100.0,p))<<'\n';return 0;};
    if(argc<3)return finish(0);error_code output_error;auto output_size=filesystem::file_size(argv[2],output_error);if(!output_error&&output_size>1000000)return finish(0);
    ifstream in(argv[1]),out(argv[2]);
    int n;if(!(in>>n)||n<3||n>1000)return finish(0);
    vector<int>a(n);for(int&x:a)if(!(in>>x))return finish(0);
    long long m;if(!(out>>m)||m<0||m>4LL*n)return finish(0);
    for(long long i=0;i<m;++i){
        int x,y;if(!(out>>x>>y)||x<=0||y<=0||x+y>=n)return finish(0);
        vector<int>b;b.reserve(n);
        b.insert(b.end(),a.end()-y,a.end());
        b.insert(b.end(),a.begin()+x,a.end()-y);
        b.insert(b.end(),a.begin(),a.begin()+x);
        a.swap(b);
    }
    string extra;if(out>>extra)return finish(0);
    for(int i=0;i<n;++i)if(a[i]!=i+1)return finish(0);
    if(m==0)return finish(100);
    double low=60.0*max(0.0,(4.0*n-m)/(2.0*n-1));
    if(low<=60)return finish(low);
    return finish(min(100.0,60.0+log((2.0*n+1.0)/m)));
}
