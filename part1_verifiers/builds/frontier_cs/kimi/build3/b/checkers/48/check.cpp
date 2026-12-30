#include <bits/stdc++.h>
using namespace std;
struct Scanner {
    string s; size_t p=0; bool bad=false;
    explicit Scanner(string x):s(move(x)){}
    bool real(double &v) {
        while(p<s.size()&&isspace((unsigned char)s[p]))++p;
        if(p==s.size())return false;
        size_t b=p; while(p<s.size()&&!isspace((unsigned char)s[p]))++p;
        if(p-b>1000){bad=true;return false;}
        string t=s.substr(b,p-b); char *e=nullptr; errno=0;
        v=strtod(t.c_str(),&e);
        return !errno&&e==t.c_str()+t.size()&&isfinite(v);
    }
    bool empty(){double x;return !real(x)&&!bad;}
};
int main(int argc,char **argv){
    try{
        if(argc!=4)throw 1;
        ifstream in(argv[1]); int n; if(!(in>>n)||n<2||n>1000000)throw 1;
        double B,R; ifstream ref(argv[3]); if(!(ref>>B>>R)||!isfinite(B)||!isfinite(R)||R<=0)throw 1;
        ifstream f(argv[2],ios::binary|ios::ate); if(!f||f.tellg()<0||f.tellg()>50000000)throw 1;
        string data((size_t)f.tellg(),'\0'); f.seekg(0);f.read(data.data(),data.size());
        Scanner sc(move(data)); vector<array<double,3>> c(n);
        for(auto &p:c)for(double &v:p){if(!sc.real(v)||v < -1e-12||v > 1+1e-12)throw 1;}
        if(sc.bad||!sc.empty())throw 1;
        double rho=1;
        for(auto&p:c)rho=min({rho,p[0],p[1],p[2],1-p[0],1-p[1],1-p[2]});
        for(int i=0;i<n;++i)for(int j=0;j<i;++j){
            double dx=c[i][0]-c[j][0],dy=c[i][1]-c[j][1],dz=c[i][2]-c[j][2];
            rho=min(rho,.5*sqrt(dx*dx+dy*dy+dz*dz));
            if(rho==0) { i=n; break; }
        }
        double points;
        if(R<=B+1e-15) points=(rho+1e-18>=R)?60:0;
        else {
            double low=60*max(0.0,(rho-B)/(R-B));
            points=low<=60?low:min(100.0,60+log(rho/R));
        }
        cout<<setprecision(12)<<"POINTS "<<points<<'\n';
    }catch(...){cout<<"POINTS 0\n";}
}
