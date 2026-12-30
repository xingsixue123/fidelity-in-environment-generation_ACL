#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    auto finish=[](double p){cout<<fixed<<setprecision(6)<<"POINTS "<<max(0.0,min(100.0,p))<<'\n';return 0;};
    if(argc<3)return finish(0);error_code output_error;auto output_size=filesystem::file_size(argv[2],output_error);if(!output_error&&output_size>8000000)return finish(0);ifstream in(argv[1]),out(argv[2]);int n;if(!(in>>n)||n<1||n>1000)return finish(0);
    vector<int>a(n);for(int&x:a)if(!(in>>x))return finish(0);
    long long x,m;if(!(out>>x>>m)||x<1||x>n||m<0||m>230LL*n)return finish(0);
    for(long long i=0;i<m;++i){int l,r,d;if(!(out>>l>>r>>d)||l<1||r>n||r-l+1!=x||(d!=0&&d!=1))return finish(0);--l;
        if(d==0)rotate(a.begin()+l,a.begin()+l+1,a.begin()+r);else rotate(a.begin()+l,a.begin()+r-1,a.begin()+r);
    }
    string extra;if(out>>extra)return finish(0);for(int i=0;i<n;++i)if(a[i]!=i+1)return finish(0);
    if(m==0)return finish(100);double low=60.0*max(0.0,(230.0*n-m)/(207.0*n));if(low<=60)return finish(low);
    return finish(min(100.0,60.0+log(23.0*n/m)));
}
