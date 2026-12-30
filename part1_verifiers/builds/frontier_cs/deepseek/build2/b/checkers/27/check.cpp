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
    if(in.size()!=2){cout<<"POINTS 0\n";return 0;}
    long long n,m; if(!parseInt(in[0],n)||!parseInt(in[1],m)||n<1||m<1||n*m>100000){cout<<"POINTS 0\n";return 0;}
    if(out.empty()){cout<<"POINTS 0\n";return 0;}
    long long k; if(!parseInt(out[0],k)||k<0||k>n*m){cout<<"POINTS 0\n";return 0;}
    if((long long)out.size()!=1+2*k){cout<<"POINTS 0\n";return 0;}
    bool trans = n>m;
    long long R = trans? m : n;
    long long C = trans? n : m;
    vector<vector<int>> rows(R);
    vector<pair<long long,long long>> pts(k);
    for(long long i=0;i<k;i++){
        long long r,c; if(!parseInt(out[1+2*i],r)||!parseInt(out[2+2*i],c)){cout<<"POINTS 0\n";return 0;}
        if(r<1||r>n||c<1||c>m){cout<<"POINTS 0\n";return 0;}
        long long rr,cc;
        if(!trans){rr=r-1;cc=c-1;} else {rr=c-1;cc=r-1;}
        pts[i]={r,c};
        rows[rr].push_back((int)cc);
    }
    sort(pts.begin(),pts.end());
    for(long long i=1;i<k;i++) if(pts[i]==pts[i-1]){cout<<"POINTS 0\n";return 0;}
    vector<int> mark(C,-1);
    for(long long i=0;i<R;i++){
        if(rows[i].size()<2) continue;
        for(int c:rows[i]) mark[c]=(int)i;
        for(long long j=i+1;j<R;j++){
            int cnt=0;
            for(int c:rows[j]){ if(mark[c]==(int)i){ if(++cnt>=2){cout<<"POINTS 0\n";return 0;} } }
        }
    }
    long double U = floorl(min(min((long double)n*sqrtl((long double)m)+(long double)m,
                                    (long double)m*sqrtl((long double)n)+(long double)n),
                                (long double)n*(long double)m));
    if(U<=0){cout<<"POINTS 0\n";return 0;}
    long double x=(long double)k;
    long double L=100.0L*min((long double)1.0,max((long double)0.0,x/(1.5L*U)));
    long double P;
    if(L<=60.0L) P=L;
    else { long double a=0.9L*U; long double r=x/a; P=min((long double)100.0,60.0L+logl(r)); }
    if(!isfinite((double)P))P=0;
    P=max((long double)0,min((long double)100,P));
    cout<<"POINTS "<<setprecision(12)<<(double)P<<"\n";
}
