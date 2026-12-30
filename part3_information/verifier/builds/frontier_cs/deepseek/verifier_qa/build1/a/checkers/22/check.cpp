#include <bits/stdc++.h>
using namespace std;
typedef unsigned long long ull;

struct Scanner {
    string data; size_t pos=0;
    explicit Scanner(const string& path, size_t cap=48u*1024*1024){
        FILE* f=fopen(path.c_str(),"rb"); if(!f) return;
        fseek(f,0,SEEK_END); long sz=ftell(f); fseek(f,0,SEEK_SET);
        if(sz<0){fclose(f);return;} if((size_t)sz>cap) sz=(long)cap;
        data.resize((size_t)sz); size_t rd=fread(data.data(),1,(size_t)sz,f); data.resize(rd); fclose(f);
    }
    void skip(){while(pos<data.size()&&isspace((unsigned char)data[pos]))pos++;}
    bool eof(){skip();return pos>=data.size();}
    bool nextInt(long long&v){
        skip(); if(pos>=data.size())return false; size_t i=pos; int sign=1;
        if(data[i]=='+'||data[i]=='-'){if(data[i]=='-')sign=-1;i++;}
        if(i>=data.size()||!isdigit((unsigned char)data[i]))return false;
        long long x=0;
        while(i<data.size()&&isdigit((unsigned char)data[i])){if(x>(LLONG_MAX-9)/10)return false;x=x*10+(data[i]-'0');i++;}
        v=sign*x;pos=i;return true;
    }
};
struct DSU{
    vector<int> p, sz;
    DSU(int n=0){init(n);} void init(int n){p.resize(n+1);sz.assign(n+1,1);for(int i=0;i<=n;i++)p[i]=i;}
    int find(int x){while(p[x]!=x){p[x]=p[p[x]];x=p[x];}return x;}
    bool unite(int a,int b){a=find(a);b=find(b);if(a==b)return false;if(sz[a]<sz[b])swap(a,b);p[b]=a;sz[a]+=sz[b];return true;}
};

int main(int argc,char**argv){
    if(argc<3){printf("POINTS 0\n");return 0;}
    try{
        Scanner in(argv[1]), out(argv[2]);
        long long N; if(!in.nextInt(N)||N<4||N>100000){printf("POINTS 0\n");return 0;}
        vector<pair<int,int>> origEdges; origEdges.reserve(N-1);
        vector<int> deg(N+1,0); deg[1]=1; // root degree counts children; add later
        // read parents of i+1
        for(int i=2;i<=N;i++){
            long long p; if(!in.nextInt(p)||p<1||p>=i){printf("POINTS 0\n");return 0;}
            origEdges.push_back({(int)p,i});
        }
        // degrees of tree
        fill(deg.begin(),deg.end(),0);
        for(auto &e:origEdges){deg[e.first]++;deg[e.second]++;}
        vector<int> leaves;
        for(int i=1;i<=N;i++) if(deg[i]==1) leaves.push_back(i);
        // ring edges between consecutive leaves (in increasing label order; labels already increasing)
        vector<pair<int,int>> ringEdges;
        int k=(int)leaves.size();
        for(int i=0;i<k;i++){ int a=leaves[i], b=leaves[(i+1)%k]; if(a!=b) ringEdges.push_back({a,b}); }
        // augmented edge pair set (unordered for coverage)
        unordered_set<ull> augmented;
        auto key=[](int a,int b)->ull{ if(a>b)swap(a,b); return (ull)a*1000000ULL+(ull)b; };
        for(auto&e:origEdges) augmented.insert(key(e.first,e.second));
        for(auto&e:ringEdges) augmented.insert(key(e.first,e.second));

        long long K; if(!out.nextInt(K)||K<1||K>4*N){printf("POINTS 0\n");return 0;}
        vector<vector<int>> X(K);
        vector<int> sizeS(N+1,0);
        for(long long i=0;i<K;i++){
            long long s; if(!out.nextInt(s)||s<0){printf("POINTS 0\n");return 0;}
            X[i].clear();
            for(long long j=0;j<s;j++){
                long long v; if(!out.nextInt(v)||v<1||v>N){printf("POINTS 0\n");return 0;}
                bool found=false;
                for(int u:X[i]) if(u==(int)v){found=true;break;}
                if(!found){
                    if((int)X[i].size()>=4){printf("POINTS 0\n");return 0;}
                    X[i].push_back((int)v);
                }
            }
            for(int v:X[i]) sizeS[v]++;
        }
        vector<pair<int,int>> newEdges; newEdges.reserve(max(0LL,K-1));
        for(long long i=0;i+1<K;i++){
            long long a,b; if(!out.nextInt(a)||!out.nextInt(b)){printf("POINTS 0\n");return 0;}
            if(a<1||a>K||b<1||b>K||a==b){printf("POINTS 0\n");return 0;}
            newEdges.push_back({(int)a,(int)b});
        }
        if(!out.eof()){printf("POINTS 0\n");return 0;}
        // validate new tree
        {
            DSU d((int)K);
            for(auto&e:newEdges) d.unite(e.first,e.second);
            int r=d.find(1);
            for(int i=2;i<=K;i++) if(d.find(i)!=r){printf("POINTS 0\n");return 0;}
            // duplicate edges check
            vector<pair<int,int>> tmp=newEdges;
            for(auto&e:tmp) if(e.first>e.second) swap(e.first,e.second);
            sort(tmp.begin(),tmp.end());
            for(size_t i=1;i<tmp.size();i++) if(tmp[i]==tmp[i-1]){printf("POINTS 0\n");return 0;}
        }
        // every original vertex must appear
        for(int v=1;v<=N;v++) if(sizeS[v]==0){printf("POINTS 0\n");return 0;}
        // connectivity of S_v via internal tree edges
        vector<int> edgeCnt(N+1,0);
        for(auto&e:newEdges){
            const vector<int>&A=X[e.first-1]; const vector<int>&B=X[e.second-1];
            for(int a:A) for(int b:B) if(a==b) edgeCnt[a]++;
        }
        for(int v=1;v<=N;v++) if(edgeCnt[v]!=sizeS[v]-1){printf("POINTS 0\n");return 0;}
        // coverage of all KOI city roads
        unordered_set<ull> covered; covered.reserve((size_t)K*6+10);
        for(long long i=0;i<K;i++){
            int s=(int)X[i].size();
            for(int a=0;a<s;a++) for(int b=a+1;b<s;b++) covered.insert(key(X[i][a],X[i][b]));
        }
        for(ull e:augmented){ if(covered.find(e)==covered.end()){printf("POINTS 0\n");return 0;} }
        double x=(double)K, nn=(double)N;
        double L=60.0*max(0.0,(5.0*nn-x)/(2.0*nn));
        double P;
        if(L<=60.0) P=L;
        else { double r=3.0*nn/x; P=60.0+log(r); if(P>100.0)P=100.0; }
        if(P<0)P=0;
        if(P>100)P=100;
        printf("POINTS %.6f\n",P);
    }catch(...){printf("POINTS 0\n");}
    return 0;
}
