#include <bits/stdc++.h>
using namespace std;
static bool parseInt(const string&s,long long&v){
    if(s.empty()) return false;
    size_t i=0; bool neg=false;
    if(s[0]=='-'){neg=true;i=1; if(i==s.size())return false;}
    else if(s[0]=='+'){i=1; if(i==s.size())return false;}
    __int128 x=0;
    for(;i<s.size();i++){ if(s[i]<'0'||s[i]>'9') return false; x=x*10+(s[i]-'0'); if(x> (__int128)4e18) return false; }
    v=(long long)(neg?-x:x); return true;
}
int main(int argc,char**argv){
    ios::sync_with_stdio(false); cin.tie(nullptr);
    if(argc<3){cout<<"POINTS 0\n";return 0;}
    ifstream fin(argv[1]);
    long long N; if(!(fin>>N) || N<1){cout<<"POINTS 0\n";return 0;}
    vector<int> S(N);
    for(long long i=0;i<N;i++){ long long z; if(!(fin>>z)){cout<<"POINTS 0\n";return 0;} S[i]=(int)z; }
    long long M; if(!(fin>>M) || M<0){cout<<"POINTS 0\n";return 0;}
    vector<int> X(M),Y(M);
    for(long long i=0;i<M;i++){ long long a,b; if(!(fin>>a>>b)){cout<<"POINTS 0\n";return 0;} X[i]=(int)a;Y[i]=(int)b; }
    ifstream fout(argv[2]);
    vector<string> tok; { string t; while(fout>>t) tok.push_back(t); }
    if(tok.empty()){cout<<"POINTS 0\n";return 0;}
    long long R;
    if(!parseInt(tok[0],R)){cout<<"POINTS 0\n";return 0;}
    if(R<0 || R>M){cout<<"POINTS 0\n";return 0;}
    if((long long)tok.size()!=2+2*R){cout<<"POINTS 0\n";return 0;}
    vector<pair<int,int>> ops(R);
    for(long long k=0;k<R;k++){
        long long a,b; if(!parseInt(tok[1+2*k],a)||!parseInt(tok[2+2*k],b)){cout<<"POINTS 0\n";return 0;}
        if(a<0||a>=N||b<0||b>=N){cout<<"POINTS 0\n";return 0;}
        ops[k]={(int)a,(int)b};
    }
    long long Vout;
    if(!parseInt(tok[1+2*R],Vout)){cout<<"POINTS 0\n";return 0;}
    vector<int> arr=S;
    __int128 sumDist=0;
    for(long long k=0;k<R;k++){
        int x=X[k],y=Y[k];
        if(x<0||x>=N||y<0||y>=N){cout<<"POINTS 0\n";return 0;}
        swap(arr[x],arr[y]);
        int u=ops[k].first, v=ops[k].second;
        sumDist += llabs((long long)u-(long long)v);
        swap(arr[u],arr[v]);
    }
    for(long long i=0;i<N;i++) if(arr[i]!=(int)i){cout<<"POINTS 0\n";return 0;}
    __int128 V=(__int128)R*sumDist;
    if(V != (__int128)Vout){cout<<"POINTS 0\n";return 0;}
    long double Bd=0,Hd=0;
    if(argc>=4){
        ifstream fr(argv[3]); fr>>Bd>>Hd;
    }
    long double v=(long double)V;
    long double P;
    if(V==0){ P=100.0L; }
    else {
        if(!(Bd>0.0L)){cout<<"POINTS 0\n";return 0;}
        long double Plow=60.0L*max((long double)0.0L,(Bd-v)/(Bd-Hd));
        if(Plow<=60.0L) P=max((long double)0.0L,Plow);
        else {
            if(!(Hd>0.0L)){cout<<"POINTS 0\n";return 0;}
            P=min((long double)100.0L,60.0L+logl(Hd/v));
        }
    }
    if(!isfinite((double)P)) P=0;
    P=max((long double)0.0L,min((long double)100.0L,P));
    cout<<setprecision(12)<<"POINTS "<<(double)P<<"\n";
    return 0;
}
