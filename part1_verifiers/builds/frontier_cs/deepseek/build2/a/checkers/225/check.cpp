#include <bits/stdc++.h>
using namespace std;
static uint64_t st;
static inline uint64_t nxt(){ st += 0x9E3779B97F4A7C15ULL; uint64_t z=st; z=(z^(z>>30))*0xBF58476D1CE4E5B9ULL; z=(z^(z>>27))*0x94D049BB133111EBULL; return z^(z>>31); }

int main(int argc,char**argv){
    if(argc<3){ printf("POINTS 0\n"); return 0; }
    FILE* fi=fopen(argv[1],"rb"); FILE* fo=fopen(argv[2],"rb");
    if(!fi){ printf("POINTS 0\n"); return 0; }
    int n,q;
    if(fscanf(fi,"%d %d",&n,&q)!=2 || n<1){ printf("POINTS 0\n"); return 0; }
    vector<int> a(n+1);
    for(int i=1;i<=n;i++){ if(fscanf(fi,"%d",&a[i])!=1){ printf("POINTS 0\n"); return 0; } }
    vector<int> ql(q), qr(q);
    for(int i=0;i<q;i++){ if(fscanf(fi,"%d %d",&ql[i],&qr[i])!=2){ printf("POINTS 0\n"); return 0; } }
    fclose(fi);

    long long cntE;
    if(!fo || fscanf(fo,"%lld",&cntE)!=1){ printf("POINTS 0\n"); return 0; }
    if(cntE < n || cntE > 2200000LL){ printf("POINTS 0\n"); return 0; }

    // random 128-bit hashes for values 1..n
    { std::random_device rd; st = ((uint64_t)rd() << 32) ^ (uint64_t)rd() ^ ((uint64_t)n * 1000003ULL); }
    vector<uint64_t> h1(n+1), h2(n+1);
    for(int i=1;i<=n;i++){ h1[i]=nxt(); h2[i]=nxt(); }
    vector<uint64_t> pre1(n+1,0), pre2(n+1,0);
    for(int i=1;i<=n;i++){ pre1[i]=pre1[i-1]^h1[a[i]]; pre2[i]=pre2[i-1]^h2[a[i]]; }
    // sparse tables for range min/max of a values
    int LOG=1; while((1<<LOG)<=n) LOG++;
    vector<vector<int>> mn(LOG, vector<int>(n+1)), mx(LOG, vector<int>(n+1));
    for(int i=1;i<=n;i++){ mn[0][i]=a[i]; mx[0][i]=a[i]; }
    for(int k=1;k<LOG;k++) for(int i=1;i+(1<<k)-1<=n;i++){
        mn[k][i]=min(mn[k-1][i], mn[k-1][i+(1<<(k-1))]);
        mx[k][i]=max(mx[k-1][i], mx[k-1][i+(1<<(k-1))]);
    }
    auto rangeMin=[&](int l,int r)->int{ int k=31-__builtin_clz(r-l+1); return min(mn[k][l],mn[k][r-(1<<k)+1]); };
    auto rangeMax=[&](int l,int r)->int{ int k=31-__builtin_clz(r-l+1); return max(mx[k][l],mx[k][r-(1<<k)+1]); };

    vector<int> mnv(cntE+1), mxv(cntE+1), sz(cntE+1);
    vector<uint64_t> hh1(cntE+1), hh2(cntE+1);
    for(int i=1;i<=n;i++){ mnv[i]=mxv[i]=a[i]; sz[i]=1; hh1[i]=h1[a[i]]; hh2[i]=h2[a[i]]; }
    long long cur=n;
    long long merges = cntE - n;
    for(long long e=0;e<merges;e++){
        long long u,v;
        if(fscanf(fo,"%lld %lld",&u,&v)!=2){ printf("POINTS 0\n"); return 0; }
        if(u<1||v<1||u>cur||v>cur){ printf("POINTS 0\n"); return 0; }

        if(u==v){ printf("POINTS 0\n"); return 0; }
        if(!(mxv[u] < mnv[v])){ printf("POINTS 0\n"); return 0; }
        cur++;
        mnv[cur]=mnv[u]; mxv[cur]=mxv[v];
        sz[cur]=sz[u]+sz[v];
        hh1[cur]=hh1[u]^hh1[v]; hh2[cur]=hh2[u]^hh2[v];
    }
    if(cur != cntE){ printf("POINTS 0\n"); return 0; }

    vector<long long> ks(q);
    for(int i=0;i<q;i++){ if(fscanf(fo,"%lld",&ks[i])!=1){ printf("POINTS 0\n"); return 0; } }
    fclose(fo);
    for(int i=0;i<q;i++){
        long long k=ks[i];
        if(k<1||k>cntE){ printf("POINTS 0\n"); return 0; }
        int l=ql[i], r=qr[i];
        int reqsz=r-l+1;
        uint64_t rq1=pre1[r]^pre1[l-1], rq2=pre2[r]^pre2[l-1];
        if(sz[k]!=reqsz || hh1[k]!=rq1 || hh2[k]!=rq2 || mnv[k]!=rangeMin(l,r) || mxv[k]!=rangeMax(l,r)){
            printf("POINTS 0\n"); return 0;
        }
    }

    double x=(double)cntE;
    double P_low=100.0*(1.0 - x/2200000.0);
    double P;
    if(x==0) P=100.0;
    else if(P_low<=60.0) P=max(0.0,P_low);
    else { double r=880000.0/x; P=min(100.0,60.0+log(r)); }
    if(P<0) P=0;
    if(P>100) P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
