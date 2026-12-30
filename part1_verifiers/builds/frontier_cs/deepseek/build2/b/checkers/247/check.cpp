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
int main(int argc,char**argv){
    if(argc<4){cout<<"POINTS 0\n";return 0;}
    vector<string> in,out,ref;
    if(!readAll(argv[1],in)||!readAll(argv[2],out)){cout<<"POINTS 0\n";return 0;}
    readAll(argv[3],ref);
    if(in.empty()){cout<<"POINTS 0\n";return 0;}
    long long N; if(!parseInt(in[0],N)||N<2||N>100||(long long)in.size()!=1+2*N){cout<<"POINTS 0\n";return 0;}
    vector<long long>A(N),B(N);
    for(long long i=0;i<N;i++){ if(!parseInt(in[1+i],A[i])||A[i]<1||A[i]>100){cout<<"POINTS 0\n";return 0;} }
    for(long long i=0;i<N;i++){ if(!parseInt(in[1+N+i],B[i])||B[i]<1||B[i]>100){cout<<"POINTS 0\n";return 0;} }
    // reachability
    long long sumA=accumulate(A.begin(),A.end(),0LL), sumB=accumulate(B.begin(),B.end(),0LL);
    bool possible=false;
    if(N==2){
        if(sumA==sumB){
            possible = (A==B);
            if(!possible){
                vector<long long> g={A[1]-1, A[0]+1};
                possible = (g==B);
            }
        }
    } else possible = (sumA==sumB);
    bool equal = (A==B);
    // output
    if(out.empty()){cout<<"POINTS 0\n";return 0;}
    if(out[0]=="No"){
        if(out.size()!=1){cout<<"POINTS 0\n";return 0;}
        cout<<"POINTS "<<(possible?0:100)<<"\n";
        return 0;
    }
    if(out[0]!="Yes"){cout<<"POINTS 0\n";return 0;}
    if(out.size()<2){cout<<"POINTS 0\n";return 0;}
    long long M; if(!parseInt(out[1],M)||M<0||M>5000000){cout<<"POINTS 0\n";return 0;}
    if((long long)out.size()!=2+2*M){cout<<"POINTS 0\n";return 0;}
    if(!possible){cout<<"POINTS 0\n";return 0;}
    vector<__int128> cur(N);
    for(long long i=0;i<N;i++) cur[i]=A[i];
    bool overflow=false;
    for(long long k=0;k<M;k++){
        long long i,j; if(!parseInt(out[2+2*k],i)||!parseInt(out[3+2*k],j)){cout<<"POINTS 0\n";return 0;}
        if(i<1||j<1||i>N||j>N||i>=j){cout<<"POINTS 0\n";return 0;}
        i--;j--;
        __int128 ai=cur[i], aj=cur[j];
        __int128 ni=aj-1, nj=ai+1;
        const __int128 LIM=(__int128)1000000000000000000LL;
        if(ni>LIM||ni<-LIM||nj>LIM||nj<-LIM){ overflow=true; break; }
        cur[i]=ni; cur[j]=nj;
    }
    if(overflow){ cout<<"POINTS 0\n"; return 0; }
    for(long long i=0;i<N;i++) if(cur[i]!=(__int128)B[i]){cout<<"POINTS 0\n";return 0;}
    // m_std
    long long mstd=0;
    if(equal){
        // zero-operation solution required for full score
        cout<<"POINTS "<<(M==0?100:0)<<"\n";
        return 0;
    }
    // read reference if available, else heuristic
    if(!ref.empty()){ long long t; if(parseInt(ref[0],t)&&t>0) mstd=t; }
    if(mstd<=0){ long long L1=0; for(long long i=0;i<N;i++)L1+=llabs(A[i]-B[i]); mstd=max(1LL,L1); }
    double Plow=60.0*max(0.0,(2.0*(double)mstd-(double)M)/(double)mstd);
    double P;
    if(Plow<=60.0) P=max(0.0,Plow);
    else { double r=(double)mstd/(double)M; P=min(100.0,60.0+log(r)); }
    if(!isfinite(P))P=0; P=max(0.0,min(100.0,P));
    cout<<"POINTS "<<setprecision(12)<<P<<"\n";
}
