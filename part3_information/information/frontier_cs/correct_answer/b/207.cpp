#include <bits/stdc++.h>
using namespace std;
int N,M; vector<int> S0, X, Y;
int neededFor(int R){
    vector<int> J(N); iota(J.begin(),J.end(),0);
    for(int k=R-1;k>=0;k--) swap(J[X[k]],J[Y[k]]);
    vector<int> pos0(N); for(int i=0;i<N;i++) pos0[S0[i]]=i;
    vector<char> vis(N,0); int cyc=0;
    for(int i=0;i<N;i++) if(!vis[i]){cyc++; int p=i; while(!vis[p]){vis[p]=1;p=pos0[J[p]];}}
    return N-cyc;
}
mt19937 rng(99);
// simulate with R rounds; returns V and swaps
long long simulate(int R, vector<pair<int,int>>&out, double aggr){
    out.assign(R,{0,0});
    vector<int> J(N); iota(J.begin(),J.end(),0);
    for(int k=R-1;k>=0;k--) swap(J[X[k]],J[Y[k]]);
    vector<int> S=S0, pos(N); for(int i=0;i<N;i++) pos[S[i]]=i;
    // mismatch set
    vector<int> mm; vector<int> where(N,-1);
    auto addm=[&](int p){ if(where[p]<0){where[p]=mm.size();mm.push_back(p);} };
    auto remm=[&](int p){ int w=where[p]; if(w>=0){ int q=mm.back(); mm[w]=q; where[q]=w; mm.pop_back(); where[p]=-1; } };
    auto upd=[&](int p){ if(S[p]!=J[p]) addm(p); else remm(p); };
    for(int p=0;p<N;p++) upd(p);
    int need; { vector<char> vis(N,0); int cyc=0; for(int i=0;i<N;i++) if(!vis[i]){cyc++; int p=i; while(!vis[p]){vis[p]=1;p=pos[J[p]];}} need=N-cyc; }
    long long sum=0; double T=1e18; 
    for(int k=0;k<R;k++){
        int a=X[k],b=Y[k];
        swap(S[a],S[b]); pos[S[a]]=a; pos[S[b]]=b; swap(J[a],J[b]);
        upd(a); upd(b);
        if(need==0) continue;
        // candidates
        long long bestc=LLONG_MAX; int bp=-1;
        auto tryp=[&](int p){ if(p<0||p>=N||where[p]<0) return; int q=pos[J[p]]; long long c=abs(p-q); if(c<bestc){bestc=c;bp=p;} };
        tryp(a);tryp(b);
        int K=min<int>(mm.size(),12);
        for(int t=0;t<K;t++) tryp(mm[rng()%mm.size()]);
        // neighbours of a,b
        for(int d=1;d<=3;d++){ tryp(a-d);tryp(a+d);tryp(b-d);tryp(b+d); }
        if(bp<0) continue;
        int slack=(R-k)-need;
        if(slack>0 && aggr>0){
            // skip if cost too high relative to running average and slack available
            double avg = sum>0? (double)sum/max(1,(int)(out.size()))*0 : 0; (void)avg;
            static double ema; if(k==0) ema=-1;
            if(ema<0) ema=bestc;
            double frac=(double)need/(R-k);
            if(bestc>ema*aggr*(1.0-frac*0.0) && (double)slack/(R-k)>0.02){ ema=0.98*ema+0.02*bestc; continue; }
            ema=0.98*ema+0.02*bestc;
        }
        int p=bp,q=pos[J[p]];
        // swap positions p,q
        swap(S[p],S[q]); pos[S[p]]=p; pos[S[q]]=q; upd(p);upd(q);
        out[k]={p,q}; sum+=abs(p-q); need--;
    }
    return sum*(long long)R;
}
int main(){
    scanf("%d",&N); S0.resize(N); for(auto&x:S0)scanf("%d",&x);
    scanf("%d",&M); X.resize(M);Y.resize(M); for(int i=0;i<M;i++)scanf("%d %d",&X[i],&Y[i]);
    int lo=0,hi=M;
    while(lo<hi){int mid=(lo+hi)/2; if(neededFor(mid)<=mid) hi=mid; else lo=mid+1;}
    int R0=lo;
    vector<pair<int,int>> best; long long bv=LLONG_MAX; int bR=R0;
    auto t0=chrono::steady_clock::now();
    auto el=[&](){return chrono::duration<double>(chrono::steady_clock::now()-t0).count();};
    vector<double> mults={1.0,1.03,1.08,1.2};
    for(double m:mults){
        int R=min<long long>(M,(long long)(R0*m)+ (m>1?1:0));
        if(R<R0) R=R0;
        if(R==0){ bR=0; best.clear(); bv=0; break; }
        for(double ag: {0.0,1.0}){
            if(el()>6.0) break;
            vector<pair<int,int>> o; long long v=simulate(R,o,ag);
            if(v<bv){bv=v;best=o;bR=R;}
        }
    }
    long long sum=0; for(auto&e:best) sum+=abs(e.first-e.second);
    printf("%d\n",bR);
    for(auto&e:best) printf("%d %d\n",e.first,e.second);
    printf("%lld\n",sum*(long long)bR);
    fprintf(stderr,"R0=%d R=%d V=%lld\n",R0,bR,sum*(long long)bR);
}
