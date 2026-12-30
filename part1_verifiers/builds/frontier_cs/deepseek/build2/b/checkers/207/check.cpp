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
static bool parseInt(const string&s,long long&v){
    if(s.empty())return false; size_t i=0;bool neg=false;
    if(s[0]=='+'||s[0]=='-'){neg=s[0]=='-';i=1;if(i==s.size())return false;}
    long long r=0;for(;i<s.size();i++){if(s[i]<'0'||s[i]>'9')return false;if(r>(LLONG_MAX-(s[i]-'0'))/10)return false;r=r*10+(s[i]-'0');}
    v=neg?-r:r;return true;
}
static bool parseDouble(const string&s,double&v){
    if(s.empty())return false; char*end=nullptr; v=strtod(s.c_str(),&end);
    if(end==s.c_str()||*end!=0)return false; if(!isfinite(v))return false; return true;
}
int main(int argc,char**argv){
    if(argc<4){cout<<"POINTS 0\n";return 0;}
    vector<string> in,out,ref; if(!readAll(argv[1],in)||!readAll(argv[2],out)){cout<<"POINTS 0\n";return 0;}
    readAll(argv[3],ref);
    if(in.size()<3){cout<<"POINTS 0\n";return 0;}
    long long N; if(!parseInt(in[0],N)||N<1||N>200000){cout<<"POINTS 0\n";return 0;}
    if((long long)in.size()<1+N+1){cout<<"POINTS 0\n";return 0;}
    vector<long long> S(N);
    for(long long i=0;i<N;i++){ if(!parseInt(in[1+i],S[i])||S[i]<0||S[i]>=N){cout<<"POINTS 0\n";return 0;} }
    long long M; if(!parseInt(in[1+N],M)||M<1||M>600000){cout<<"POINTS 0\n";return 0;}
    if((long long)in.size()!=1+N+1+2*M){cout<<"POINTS 0\n";return 0;}
    vector<int> jx(M),jy(M);
    for(long long i=0;i<M;i++){ long long x,y; if(!parseInt(in[2+N+2*i],x)||!parseInt(in[3+N+2*i],y)){cout<<"POINTS 0\n";return 0;} if(x<0||x>=N||y<0||y>=N){cout<<"POINTS 0\n";return 0;} jx[i]=(int)x;jy[i]=(int)y; }
    if(out.empty()){cout<<"POINTS 0\n";return 0;}
    long long R; if(!parseInt(out[0],R)||R<0||R>M){cout<<"POINTS 0\n";return 0;}
    if((long long)out.size()!=2+2*R){cout<<"POINTS 0\n";return 0;}
    vector<long long> Vrep(1);
    if(!parseInt(out[1+2*R],Vrep[0])){cout<<"POINTS 0\n";return 0;}
    vector<int> A(N); for(long long i=0;i<N;i++)A[i]=(int)S[i];
    unsigned long long sumdist=0;
    for(long long k=0;k<R;k++){
        long long u,v; if(!parseInt(out[1+2*k],u)||!parseInt(out[2+2*k],v)){cout<<"POINTS 0\n";return 0;}
        if(u<0||v<0||u>=N||v>=N){cout<<"POINTS 0\n";return 0;}
        int x=jx[k],y=jy[k]; if(x!=y) swap(A[x],A[y]);
        if(u!=v) swap(A[u],A[v]);
        sumdist += (unsigned long long)llabs(u-v);
    }
    for(long long i=0;i<N;i++) if(A[i]!=i){cout<<"POINTS 0\n";return 0;}
    unsigned long long actualV = (unsigned long long)R * sumdist;
    if((unsigned long long)Vrep[0] != actualV){cout<<"POINTS 0\n";return 0;}
    if(actualV==0){cout<<"POINTS 100\n";return 0;}
    double B=0,H=0;
    if(!ref.empty()){ if(!parseDouble(ref[0],B))B=0; if(ref.size()>1) parseDouble(ref[1],H); }
    if(!(H>0) || !(B>H)) { // fallback heuristic
        long double n3=(long double)N*N*N;
        H=(double)ceill(n3/6.0L); B=2.0*H;
    }
    double V=(double)actualV;
    double Plow=60.0*max(0.0,(B-V)/(B-H));
    double P;
    if(Plow<=60.0) P=max(0.0,Plow);
    else P=min(100.0,60.0+log(H/V));
    if(!isfinite(P))P=0; P=max(0.0,min(100.0,P));
    cout<<"POINTS "<<setprecision(12)<<P<<"\n";
}
