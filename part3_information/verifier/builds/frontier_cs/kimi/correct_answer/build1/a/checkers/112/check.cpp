#include <bits/stdc++.h>
using namespace std;
struct R{FILE*f;R(const char*p){f=fopen(p,"rb");}~R(){if(f)fclose(f);}bool tok(string&s){s.clear();if(!f)return 0;int c;do{c=fgetc(f);if(c==EOF)return 0;}while(isspace(c));do{if(s.size()>10000)return 0;s+=char(c);c=fgetc(f);}while(c!=EOF&&!isspace(c));return 1;}bool real(long double&x){string s;if(!tok(s))return 0;char*e;errno=0;x=strtold(s.c_str(),&e);return e==s.c_str()+s.size()&&errno!=ERANGE&&isfinite(x);}};
int main(int argc,char**argv){
    if(argc<4){cout<<"POINTS 0\n";return 0;}ifstream in(argv[1]);int n;in>>n;ifstream ref(argv[3]);long double reference;if(!(ref>>reference)||!(reference>0)){cout<<"POINTS 0\n";return 0;}R out(argv[2]);long double claim;if(!out.real(claim)||claim<0){cout<<"POINTS 0\n";return 0;}
    vector<array<long double,3>>p(n);for(auto &a:p)for(auto &x:a)if(!out.real(x)){cout<<"POINTS 0\n";return 0;}string extra;if(out.tok(extra)){cout<<"POINTS 0\n";return 0;}
    for(auto&a:p){long double d=sqrtl(a[0]*a[0]+a[1]*a[1]+a[2]*a[2]);if(d>1+1e-9L&&fabs(d-1)>1e-9L*fabsl(d)){cout<<"POINTS 0\n";return 0;}}
    long double actual=4;for(int i=0;i<n;i++)for(int j=0;j<i;j++){long double d=0;for(int z=0;z<3;z++)d+=(p[i][z]-p[j][z])*(p[i][z]-p[j][z]);actual=min(actual,sqrtl(d));}
    long double tol=max((long double)1e-6,1e-6L*max(fabsl(actual),fabsl(claim)));if(fabsl(actual-claim)>tol){cout<<"POINTS 0\n";return 0;}
    long double low=60*claim/reference;long double pts=low<=60?low:min((long double)100,60+log(claim/reference));cout<<setprecision(12)<<"POINTS "<<(double)pts<<"\n";
}
