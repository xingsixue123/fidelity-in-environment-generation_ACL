#include <bits/stdc++.h>
using namespace std;

struct Reader {
    FILE* f;
    char buf[1<<16]; size_t p=0,n=0;
    explicit Reader(const char* path):f(fopen(path,"rb")){}
    ~Reader(){if(f) fclose(f);}
    int get(){if(p==n){n=fread(buf,1,sizeof(buf),f);p=0;if(!n)return EOF;}return (unsigned char)buf[p++];}
    bool integer(int &x){
        int c; do{c=get();}while(c!=EOF && isspace(c));
        if(c==EOF)return false;
        bool neg=false; if(c=='-'){neg=true;c=get();}
        if(c<'0'||c>'9')return false;
        long long v=0;
        do {v=v*10+c-'0';if(v>INT_MAX)return false;c=get();}while(c>='0'&&c<='9');
        if(c!=EOF&&!isspace(c))return false;
        x=neg?-v:v;return true;
    }
    bool end(){int c;while((c=get())!=EOF)if(!isspace(c))return false;return true;}
};
struct Node {uint64_t h1,h2; uint16_t lo,hi,sz;};
static uint64_t splitmix(uint64_t &x){x+=0x9e3779b97f4a7c15ULL;uint64_t z=x;z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;z=(z^(z>>27))*0x94d049bb133111ebULL;return z^(z>>31);}

double solve(const char* in,const char* out){
    try{if(filesystem::file_size(out)>100000000)return 0;}catch(...){return 0;}
    Reader I(in),O(out);if(!I.f||!O.f)return 0;
    int n,q;if(!I.integer(n)||!I.integer(q)||n<1||n>4096||q<1||q>65536)return 0;
    vector<int>a(n+1);vector<char> seen(n+1);
    for(int i=1;i<=n;i++){if(!I.integer(a[i])||a[i]<1||a[i]>n||seen[a[i]])return 0;seen[a[i]]=1;}
    vector<pair<int,int>> req(q);
    for(auto &r:req)if(!I.integer(r.first)||!I.integer(r.second)||r.first<1||r.second>n||r.first>r.second)return 0;
    int total;if(!O.integer(total)||total<n||total>2200000)return 0;
    uint64_t seed=chrono::high_resolution_clock::now().time_since_epoch().count() ^ random_device{}();
    vector<uint64_t> salt1(n+1),salt2(n+1),pre1(n+1),pre2(n+1);
    for(int v=1;v<=n;v++){salt1[v]=splitmix(seed);salt2[v]=splitmix(seed);}
    for(int i=1;i<=n;i++){pre1[i]=pre1[i-1]+salt1[a[i]];pre2[i]=pre2[i-1]+salt2[a[i]];}
    vector<Node> nodes(total+1);
    for(int i=1;i<=n;i++)nodes[i]={salt1[a[i]],salt2[a[i]],(uint16_t)a[i],(uint16_t)a[i],1};
    for(int id=n+1;id<=total;id++){
        int u,v;if(!O.integer(u)||!O.integer(v)||u<1||v<1||u>=id||v>=id)return 0;
        auto &U=nodes[u],&V=nodes[v];
        if(U.hi>=V.lo)return 0;
        nodes[id]={U.h1+V.h1,U.h2+V.h2,U.lo,V.hi,(uint16_t)(U.sz+V.sz)};
    }
    for(auto [l,r]:req){
        int k;if(!O.integer(k)||k<1||k>total)return 0;
        const auto &x=nodes[k];
        if(x.sz!=r-l+1||x.h1!=pre1[r]-pre1[l-1]||x.h2!=pre2[r]-pre2[l-1])return 0;
    }
    if(!O.end())return 0;
    double low=100.0*(1.0-total/2200000.0);
    return low<=60?max(0.0,low):min(100.0,60+log(880000.0/total));
}
int main(int argc,char**argv){double p=0;if(argc>=3)try{p=solve(argv[1],argv[2]);}catch(...){}cout<<"POINTS "<<setprecision(15)<<p<<'\n';}
