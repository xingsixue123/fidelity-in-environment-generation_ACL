#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    ios::sync_with_stdio(false); cin.tie(nullptr);
    if(argc<3){cout<<"POINTS 0\n";return 0;}
    ifstream fin(argv[1]), fout(argv[2]);
    int N,M;
    if(!(fin>>N>>M) || N<1 || M<0){cout<<"POINTS 0\n";return 0;}
    vector<int> U(M),V(M);
    for(int i=0;i<M;i++){ if(!(fin>>U[i]>>V[i])){cout<<"POINTS 0\n";return 0;} }
    vector<int> x(N);
    for(int i=0;i<N;i++){ if(!(fout>>x[i]) || (x[i]!=0 && x[i]!=1)){cout<<"POINTS 0\n";return 0;} }
    string extra;
    if(fout>>extra){cout<<"POINTS 0\n";return 0;}
    long long K=0;
    for(int v:x) K+=v;
    for(int i=0;i<M;i++){
        if(x[U[i]-1] && x[V[i]-1]){cout<<"POINTS 0\n";return 0;}
    }
    long double R=0;
    if(argc>=4){ifstream fr(argv[3]); fr>>R;}
    if(!(R>0)){cout<<"POINTS 0\n";return 0;}
    long double k=(long double)K;
    long double L=60.0L*k/R;
    long double P;
    if(L<=60.0L) P=max((long double)0.0L,L);
    else { long double ratio=k/R; P=min((long double)100.0L,60.0L+logl(ratio)); }
    if(!isfinite((double)P)) P=0;
    P=max((long double)0.0L,min((long double)100.0L,P));
    cout<<setprecision(12)<<"POINTS "<<(double)P<<"\n";
    return 0;
}
