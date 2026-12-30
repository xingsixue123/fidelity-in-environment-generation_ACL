#include <bits/stdc++.h>
using namespace std;
static bool readAll(const string& path, vector<string>& tok) {
    ifstream f(path, ios::binary); if (!f) return false;
    f.seekg(0,ios::end); long long fsz=f.tellg(); f.seekg(0);
    if(fsz<0||fsz>64LL*1024*1024) return false;
    string s((istreambuf_iterator<char>(f)), istreambuf_iterator<char>());
    size_t i=0,n=s.size();
    while(i<n){ while(i<n&&isspace((unsigned char)s[i]))i++; if(i>=n)break; size_t j=i; while(j<n&&!isspace((unsigned char)s[j]))j++; tok.push_back(s.substr(i,j-i)); i=j; }
    return true;
}
static bool parseInt(const string& s, long long& v){
    if(s.empty())return false; size_t i=0; bool neg=false;
    if(s[0]=='+'||s[0]=='-'){neg=s[0]=='-';i=1;if(i==s.size())return false;}
    long long r=0; for(;i<s.size();i++){ if(s[i]<'0'||s[i]>'9')return false; if(r>(LLONG_MAX-(s[i]-'0'))/10)return false; r=r*10+(s[i]-'0'); }
    v=neg?-r:r; return true;
}
int main(int argc,char**argv){
    if(argc<4){cout<<"POINTS 0\n";return 0;}
    vector<string> in,out,ref;
    if(!readAll(argv[1],in)||!readAll(argv[2],out)){cout<<"POINTS 0\n";return 0;}
    readAll(argv[3],ref);
    if(in.size()<2){cout<<"POINTS 0\n";return 0;}
    long long N,M; if(!parseInt(in[0],N)||!parseInt(in[1],M)||N<1||N>100000||M<0||(long long)in.size()!=2+2*M){cout<<"POINTS 0\n";return 0;}
    vector<long long> eu(M),ev(M);
    for(long long i=0;i<M;i++){ long long u,v; if(!parseInt(in[2+2*i],u)||!parseInt(in[3+2*i],v)){cout<<"POINTS 0\n";return 0;} eu[i]=u-1;ev[i]=v-1; if(eu[i]<0||eu[i]>=N||ev[i]<0||ev[i]>=N){cout<<"POINTS 0\n";return 0;} }
    long long R=0; if(!ref.empty()){long long t;if(parseInt(ref[0],t))R=t;} if(R<=0)R=1;
    if((long long)out.size()!=N){cout<<"POINTS 0\n";return 0;}
    vector<unsigned char> sel(N,0);
    long long K=0;
    for(long long i=0;i<N;i++){ long long x; if(!parseInt(out[i],x)||(x!=0&&x!=1)){cout<<"POINTS 0\n";return 0;} sel[i]=(unsigned char)x; K+=x; }
    for(long long i=0;i<M;i++){ if(sel[eu[i]]&&sel[ev[i]]){cout<<"POINTS 0\n";return 0;} }
    double Plow=60.0*(double)K/(double)R;
    double P;
    if(Plow<=60.0) P=max(0.0,Plow);
    else P=min(100.0,60.0+log((double)K/(double)R));
    if(!isfinite(P))P=0; P=max(0.0,min(100.0,P));
    cout<<"POINTS "<<setprecision(12)<<P<<"\n";
}
