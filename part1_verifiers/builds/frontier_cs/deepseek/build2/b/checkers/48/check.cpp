#include <bits/stdc++.h>
using namespace std;
static bool readAll(const string& path, vector<string>& tok){
    ifstream f(path,ios::binary); if(!f)return false;
    f.seekg(0,ios::end); long long sz=f.tellg(); f.seekg(0);
    if(sz<0||sz>64LL*1024*1024) return false;
    string s((istreambuf_iterator<char>(f)),istreambuf_iterator<char>());
    size_t i=0,n=s.size();
    while(i<n){while(i<n&&isspace((unsigned char)s[i]))i++; if(i>=n)break; size_t j=i; while(j<n&&!isspace((unsigned char)s[j]))j++; tok.push_back(s.substr(i,j-i)); i=j;}
    return true;
}
static bool parseDouble(const string&s,double&v){
    if(s.empty())return false; char*end=nullptr; v=strtod(s.c_str(),&end);
    if(end==s.c_str()||*end!=0)return false; if(!isfinite(v))return false; return true;
}
static bool parseLL(const string&s,long long&v){
    if(s.empty())return false; size_t i=0;bool neg=false;
    if(s[0]=='+'||s[0]=='-'){neg=s[0]=='-';i=1;if(i==s.size())return false;}
    long long r=0;for(;i<s.size();i++){if(s[i]<'0'||s[i]>'9')return false;if(r>(LLONG_MAX-(s[i]-'0'))/10)return false;r=r*10+(s[i]-'0');}
    v=neg?-r:r;return true;
}
int main(int argc,char**argv){
    if(argc<4){cout<<"POINTS 0\n";return 0;}
    vector<string> in,out,ref; if(!readAll(argv[1],in)||!readAll(argv[2],out)){cout<<"POINTS 0\n";return 0;}
    readAll(argv[3],ref);
    if(in.size()!=1){cout<<"POINTS 0\n";return 0;}
    long long n; if(!parseLL(in[0],n)||n<1||n>200000){cout<<"POINTS 0\n";return 0;}
    if((long long)out.size()!=3*n){cout<<"POINTS 0\n";return 0;}
    vector<double> x(n),y(n),z(n);
    for(long long i=0;i<n;i++){
        if(!parseDouble(out[3*i],x[i])||!parseDouble(out[3*i+1],y[i])||!parseDouble(out[3*i+2],z[i])){cout<<"POINTS 0\n";return 0;}
        if(x[i]<-1e-12||x[i]>1+1e-12||y[i]<-1e-12||y[i]>1+1e-12||z[i]<-1e-12||z[i]>1+1e-12){cout<<"POINTS 0\n";return 0;}
        x[i]=min(1.0,max(0.0,x[i])); y[i]=min(1.0,max(0.0,y[i])); z[i]=min(1.0,max(0.0,z[i]));
    }
    double rho=1e100;
    for(long long i=0;i<n;i++){
        double fd=min(min(x[i],1.0-x[i]),min(y[i],1.0-y[i]));
        fd=min(fd,min(z[i],1.0-z[i]));
        if(fd<rho) rho=fd;
    }
    for(long long i=0;i<n;i++) for(long long j=i+1;j<n;j++){
        double dx=x[i]-x[j], dy=y[i]-y[j], dz=z[i]-z[j];
        double d=sqrt(dx*dx+dy*dy+dz*dz);
        double r=0.5*d;
        if(r<rho) rho=r;
    }
    if(!isfinite(rho)) rho=0;
    double B=0,R=0;
    if(!ref.empty()){
        if(!parseDouble(ref[0],B)) B=0;
        if(ref.size()>1) parseDouble(ref[1],R);
    }
    double P;
    if(R<=B+1e-15){
        P=(rho+1e-18>=R)?60.0:0.0;
    } else {
        double Lv=60.0*max(0.0,(rho-B)/(R-B));
        if(Lv<=60.0) P=max(0.0,Lv);
        else P=min(100.0,60.0+log(rho/R));
    }
    if(!isfinite(P))P=0; P=max(0.0,min(100.0,P));
    cout<<"POINTS "<<setprecision(12)<<P<<"\n";
}
