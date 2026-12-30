#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    auto finish=[](double p){cout<<fixed<<setprecision(6)<<"POINTS "<<max(0.0,min(100.0,p))<<'\n';return 0;};
    if(argc<4)return finish(0);error_code output_error;auto output_size=filesystem::file_size(argv[2],output_error);if(!output_error&&output_size>1000000)return finish(0);ifstream in(argv[1]),out(argv[2]),ref(argv[3]);int n;if(!(in>>n)||n<2||n>1000)return finish(0);double R;if(!(ref>>R)||!(R>0)||!isfinite(R))return finish(0);
    double claimed;if(!(out>>claimed)||!isfinite(claimed))return finish(0);vector<array<double,3>>p(n);
    for(auto&v:p){for(double&x:v)if(!(out>>x)||!isfinite(x))return finish(0);double norm=sqrt(v[0]*v[0]+v[1]*v[1]+v[2]*v[2]);if(norm>1.0+1e-9*max(1.0,norm))return finish(0);}
    string extra;if(out>>extra)return finish(0);double actual=numeric_limits<double>::infinity();
    for(int i=0;i<n;++i)for(int j=0;j<i;++j){double dx=p[i][0]-p[j][0],dy=p[i][1]-p[j][1],dz=p[i][2]-p[j][2];actual=min(actual,sqrt(dx*dx+dy*dy+dz*dz));}
    if(abs(claimed-actual)>1e-6*max(abs(actual),abs(claimed)))return finish(0);
    double low=60.0*claimed/R;if(low<=60)return finish(max(0.0,low));return finish(min(100.0,60.0+log(claimed/R)));
}
