#include <bits/stdc++.h>
using namespace std;
static bool readAll(const string& path, vector<string>& tok){
    ifstream f(path,ios::binary); if(!f)return false;
    f.seekg(0,ios::end); long long sz=f.tellg(); f.seekg(0);
    if(sz<0||sz>128LL*1024*1024) return false;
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
    vector<string> in,out,ref; if(!readAll(argv[1],in)||!readAll(argv[2],out)){cout<<"POINTS 0\n";return 0;}
    readAll(argv[3],ref);
    if(in.size()!=1){cout<<"POINTS 0\n";return 0;}
    long long n; if(!parseInt(in[0],n)||n<1||n>5000000){cout<<"POINTS 0\n";return 0;}
    if((long long)out.size()!=n){cout<<"POINTS 0\n";return 0;}
    vector<signed char> f(n+1);
    for(long long i=1;i<=n;i++){
        long long v; if(!parseInt(out[i-1],v)||(v!=1&&v!=-1)){cout<<"POINTS 0\n";return 0;}
        f[i]=(signed char)v;
    }
    // complete multiplicativity
    for(long long a=1;a<=n;a++){
        int fa=f[a];
        long long lim=n/a;
        for(long long b=1;b<=lim;b++){
            if((int)f[a*b] != fa*(int)f[b]){cout<<"POINTS 0\n";return 0;}
        }
    }
    long long R=1; if(!ref.empty()){long long t;if(parseInt(ref[0],t)&&t>0)R=t;}
    long long s=0, M=0;
    for(long long i=1;i<=n;i++){ s+=f[i]; long long a=llabs(s); if(a>M)M=a; }
    if(M<1)M=1;
    double L=60.0*(double)R/(double)M;
    double P;
    if(L<=60.0) P=max(0.0,L);
    else P=min(100.0,60.0+log((double)R/(double)M));
    if(!isfinite(P))P=0; P=max(0.0,min(100.0,P));
    cout<<"POINTS "<<setprecision(12)<<P<<"\n";
}
