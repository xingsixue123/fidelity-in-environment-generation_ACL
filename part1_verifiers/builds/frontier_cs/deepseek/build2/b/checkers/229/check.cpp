#include <bits/stdc++.h>
using namespace std;
static bool readAll(const string& path, vector<string>& tok){
    ifstream f(path,ios::binary); if(!f)return false;
    f.seekg(0,ios::end); long long fsz=f.tellg(); f.seekg(0);
    if(fsz<0||fsz>64LL*1024*1024) return false;
    string s((istreambuf_iterator<char>(f)),istreambuf_iterator<char>());
    size_t i=0,n=s.size();
    while(i<n){while(i<n&&isspace((unsigned char)s[i]))i++; if(i>=n)break; size_t j=i; while(j<n&&!isspace((unsigned char)s[j]))j++; tok.push_back(s.substr(i,j-i)); i=j;}
    return true;
}
static bool parseInt(const string&s,long long&v){
    if(s.empty())return false; size_t i=0;bool neg=false;
    if(s[0]=='+'||s[0]=='-'){neg=s[0]=='-';i=1;if(i==s.size())return false;}
    long long r=0;for(;i<s.size();i++){if(s[i]<'0'||s[i]>'9')return false;if(r>(LLONG_MAX-(s[i]-'0'))/10)return false;r=r*10+(s[i]-'0');}
    v=neg?-r:r;return true;
}
int main(int argc,char**argv){
    if(argc<4){cout<<"POINTS 0\n";return 0;}
    vector<string> in,out; if(!readAll(argv[1],in)||!readAll(argv[2],out)){cout<<"POINTS 0\n";return 0;}
    if(in.size()<2){cout<<"POINTS 0\n";return 0;}
    long long n,x; if(!parseInt(in[0],n)||!parseInt(in[1],x)||n<1||n>200000||x<0){cout<<"POINTS 0\n";return 0;}
    if((long long)in.size()!=2+n){cout<<"POINTS 0\n";return 0;}
    vector<long long> t(n);
    for(long long i=0;i<n;i++){ if(!parseInt(in[2+i],t[i])){cout<<"POINTS 0\n";return 0;} }
    if(out.size()!=31){cout<<"POINTS 0\n";return 0;}
    long long claimed; if(!parseInt(out[0],claimed)||claimed<0||claimed>n){cout<<"POINTS 0\n";return 0;}
    vector<long long> diff(n+2,0);
    for(int j=0;j<10;j++){
        long long l,r,d; if(!parseInt(out[1+3*j],l)||!parseInt(out[2+3*j],r)||!parseInt(out[3+3*j],d)){cout<<"POINTS 0\n";return 0;}
        if(l<1||r<l||r>n||d<-x||d>x){cout<<"POINTS 0\n";return 0;}
        l--; r--;
        diff[l]+=d; diff[r+1]-=d;
    }
    vector<long long> a(n); long long cur=0;
    for(long long i=0;i<n;i++){cur+=diff[i]; a[i]=t[i]+cur;}
    vector<long long> tails; tails.reserve(n);
    for(long long v:a){
        auto it=lower_bound(tails.begin(),tails.end(),v);
        if(it==tails.end()) tails.push_back(v); else *it=v;
    }
    long long L=(long long)tails.size();
    if(L!=claimed){cout<<"POINTS 0\n";return 0;}
    double Plow=100.0*(double)L/(double)n;
    double P;
    if(Plow<=60.0) P=max(0.0,Plow);
    else { double aref=0.6*(double)n; P=min(100.0,60.0+log((double)L/aref)); }
    if(!isfinite(P))P=0; P=max(0.0,min(100.0,P));
    cout<<"POINTS "<<setprecision(12)<<P<<"\n";
}
