#include <bits/stdc++.h>
using namespace std;
struct DSU{
    vector<int> p;
    DSU(int n=0):p(n){iota(p.begin(),p.end(),0);}
    int find(int x){while(p[x]!=x){p[x]=p[p[x]];x=p[x];}return x;}
    bool unite(int a,int b){a=find(a);b=find(b);if(a==b)return false;p[a]=b;return true;}
};
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    ifstream fin(argv[1]); if(!fin){printf("POINTS 0\n");return 0;}
    long long N; if(!(fin>>N)){printf("POINTS 0\n");return 0;}
    if(N<1||N>100000){printf("POINTS 0\n");return 0;}
    vector<int> deg(N+1,0);
    vector<pair<int,int>> treeEdges; treeEdges.reserve(max(0LL,N-1));
    for(long long i=2;i<=N;i++){
        long long p; if(!(fin>>p)){printf("POINTS 0\n");return 0;}
        if(p<1||p>i-1){printf("POINTS 0\n");return 0;}
        treeEdges.push_back({(int)p,(int)i});
        deg[p]++; deg[i]++;
    }
    vector<int> leaves;
    for(int i=1;i<=N;i++) if(deg[i]==1) leaves.push_back(i);
    vector<pair<int,int>> ring; ring.reserve(leaves.size());
    int kk=leaves.size();
    if(kk>=2){
        for(int i=0;i<kk;i++){
            int u=leaves[i], v=leaves[(i+1)%kk];
            if(u!=v) ring.push_back({u,v});
        }
    }
    // read output
    ifstream fout(argv[2],ios::binary);
    string data; {
        const size_t CAP=64ull*1024*1024;
        char buf[65536];
        while(fout && data.size()<CAP){
            fout.read(buf,sizeof(buf)); streamsize got=fout.gcount(); if(got<=0)break;
            data.append(buf,(size_t)got);
            if(data.size()>CAP){printf("POINTS 0\n");return 0;}
        }
    }
    const char* ptr=data.c_str(); const char* endp=ptr+data.size();
    auto nextInt=[&](long long &v)->bool{
        while(ptr<endp && isspace((unsigned char)*ptr)) ptr++;
        if(ptr>=endp) return false;
        bool neg=false; if(*ptr=='-'){neg=true;ptr++;}
        if(ptr>=endp || !isdigit((unsigned char)*ptr)) return false;
        long long x=0;
        while(ptr<endp && isdigit((unsigned char)*ptr)){
            x=x*10+(*ptr-'0');
            if(x> (1LL<<60)) return false;
            ptr++;
        }
        v=neg?-x:x; return true;
    };
    long long K; if(!nextInt(K)){printf("POINTS 0\n");return 0;}
    if(K<1 || K>4*N){printf("POINTS 0\n");return 0;}
    vector<vector<int>> sets(K);
    vector<vector<int>> contain(N+1);
    for(long long i=0;i<K;i++){
        long long s; if(!nextInt(s)){printf("POINTS 0\n");return 0;}
        if(s<0||s>4){printf("POINTS 0\n");return 0;}
        sets[i].reserve((size_t)s);
        vector<int> tmp;
        for(long long j=0;j<s;j++){
            long long v; if(!nextInt(v)){printf("POINTS 0\n");return 0;}
            if(v<1||v>N){printf("POINTS 0\n");return 0;}
            tmp.push_back((int)v);
        }
        sort(tmp.begin(),tmp.end());
        for(size_t j=0;j<tmp.size();j++){
            if(j && tmp[j]==tmp[j-1]){printf("POINTS 0\n");return 0;}
        }
        sets[i]=tmp;
        for(int v:tmp) contain[v].push_back((int)i);
    }
    DSU dsu((int)K);
    vector<pair<int,int>> newEdges; newEdges.reserve((size_t)K);
    for(long long i=0;i<K-1;i++){
        long long a,b; if(!nextInt(a)||!nextInt(b)){printf("POINTS 0\n");return 0;}
        if(a<1||a>K||b<1||b>K||a==b){printf("POINTS 0\n");return 0;}
        if(!dsu.unite((int)(a-1),(int)(b-1))){printf("POINTS 0\n");return 0;}
        newEdges.push_back({(int)(a-1),(int)(b-1)});
    }
    int root=dsu.find(0);
    for(int i=1;i<(int)K;i++) if(dsu.find(i)!=root){printf("POINTS 0\n");return 0;}
    // coverage: mark all pairs appearing together in some Xi
    unordered_set<long long> covered;
    covered.reserve((size_t)K*8+16);
    long long base=N+1;
    for(auto &st:sets){
        int sz=st.size();
        for(int i=0;i<sz;i++)for(int j=i+1;j<sz;j++){
            covered.insert((long long)st[i]*base+st[j]);
        }
    }
    for(auto &e:treeEdges){
        int a=e.first,b=e.second; if(a>b) swap(a,b);
        if(!covered.count((long long)a*base+b)){printf("POINTS 0\n");return 0;}
    }
    for(auto &e:ring){
        int a=e.first,b=e.second; if(a>b) swap(a,b);
        if(!covered.count((long long)a*base+b)){printf("POINTS 0\n");return 0;}
    }
    // Sj non-empty
    for(int j=1;j<=N;j++) if(contain[j].empty()){printf("POINTS 0\n");return 0;}
    // connectivity: induced edges count == |Sj|-1
    vector<int> ec(N+1,0);
    for(auto &e:newEdges){
        auto &A=sets[e.first]; auto &B=sets[e.second];
        int i=0,j=0;
        while(i<(int)A.size() && j<(int)B.size()){
            if(A[i]==B[j]){ec[A[i]]++;i++;j++;}
            else if(A[i]<B[j]) i++; else j++;
        }
    }
    for(int j=1;j<=N;j++){
        if(ec[j] != (int)contain[j].size()-1){printf("POINTS 0\n");return 0;}
    }
    double NN=(double)N, KK=(double)K;
    double L=60.0*max(0.0,(5.0*NN-KK)/(2.0*NN));
    double P;
    if(K==0) P=100;
    else if(L<=60.0) P=max(0.0,L);
    else { double r=3.0*NN/KK; P=min(100.0,60.0+log(r)); }
    if(!isfinite(P))P=0;
    P=max(0.0,min(100.0,P));
    printf("POINTS %.10f\n",P);
    return 0;
}
