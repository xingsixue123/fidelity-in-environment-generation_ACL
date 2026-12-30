#include <bits/stdc++.h>
using namespace std;
struct DSU { vector<int> p; DSU(int n):p(n+1){iota(p.begin(),p.end(),0);} int get(int x){return p[x]==x?x:p[x]=get(p[x]);} bool unite(int x,int y){x=get(x);y=get(y);if(x==y)return false;p[x]=y;return true;} };
static uint64_t key(int x,int y){if(x>y)swap(x,y);return (uint64_t(uint32_t(x))<<32)|uint32_t(y);}
int main(int argc,char**argv){
    double score=0;
    if(argc<4){cout<<"POINTS 0\n";return 0;}
    ifstream in(argv[1]),out(argv[2]);out.seekg(0,ios::end);
    if(out.tellg()>50000000){cout<<"POINTS 0\n";return 0;}out.seekg(0);
    int n;if(!(in>>n))return 1;
    vector<int> parent(n+1),deg(n+1);
    unordered_set<uint64_t> needed;needed.reserve(4*n);
    for(int i=2;i<=n;i++){in>>parent[i];deg[parent[i]]++;deg[i]++;needed.insert(key(i,parent[i]));}
    vector<int> leaves;for(int i=1;i<=n;i++)if(deg[i]==1)leaves.push_back(i);
    for(int i=0;i<(int)leaves.size();i++)needed.insert(key(leaves[i],leaves[(i+1)%leaves.size()]));
    int k;if(!(out>>k)||k<1||k>4*n){cout<<"POINTS 0\n";return 0;}
    vector<array<int,4>> bag(k+1);
    vector<unsigned char> sz(k+1);
    vector<int> occ(n+1),linked(n+1);
    for(int i=1;i<=k;i++){
        int q;if(!(out>>q)||q<0){cout<<"POINTS 0\n";return 0;}
        vector<int> a;
        for(int j=0;j<q;j++){int v;if(!(out>>v)||v<1||v>n){cout<<"POINTS 0\n";return 0;}if(find(a.begin(),a.end(),v)==a.end()){a.push_back(v);if(a.size()>4){cout<<"POINTS 0\n";return 0;}}}
        sort(a.begin(),a.end());a.erase(unique(a.begin(),a.end()),a.end());
        if(a.size()>4){cout<<"POINTS 0\n";return 0;}
        sz[i]=a.size();for(int j=0;j<(int)a.size();j++){bag[i][j]=a[j];occ[a[j]]++;}
        for(int x=0;x<(int)a.size();x++)for(int y=x+1;y<(int)a.size();y++)needed.erase(key(a[x],a[y]));
    }
    DSU dsu(k);
    for(int i=1;i<k;i++){
        int u,v;if(!(out>>u>>v)||u<1||u>k||v<1||v>k||!dsu.unite(u,v)){cout<<"POINTS 0\n";return 0;}
        for(int x=0;x<sz[u];x++)for(int y=0;y<sz[v];y++)if(bag[u][x]==bag[v][y])linked[bag[u][x]]++;
    }
    out>>ws;if(out.peek()!=char_traits<char>::eof()){cout<<"POINTS 0\n";return 0;}
    if(needed.empty()){
        bool good=true;for(int i=1;i<=n;i++)if(!occ[i]||linked[i]!=occ[i]-1){good=false;break;}
        if(good){double low=60*max(0.0,(5.0*n-k)/(2.0*n));score=low<=60?low:min(100.0,60+log(3.0*n/k));}
    }
    cout<<fixed<<setprecision(12)<<"POINTS "<<score<<'\n';
}
