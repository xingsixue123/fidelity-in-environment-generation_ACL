#include <bits/stdc++.h>
using namespace std;
struct DSU {
    vector<int> p;
    DSU(int n):p(n,-1){}
    int find(int x){while(p[x]>=0){if(p[p[x]]>=0)p[x]=p[p[x]];x=p[x];}return x;}
    bool join(int a,int b){a=find(a);b=find(b);if(a==b)return false;if(p[a]>p[b])swap(a,b);p[a]+=p[b];p[b]=a;return true;}
};
static uint64_t key(int a,int b){if(a>b)swap(a,b);return (uint64_t)(uint32_t)a<<32|(uint32_t)b;}
int main(int argc,char**argv){
    auto finish=[](double p){cout<<fixed<<setprecision(6)<<"POINTS "<<max(0.0,min(100.0,p))<<'\n';return 0;};
    if(argc<3)return finish(0);error_code output_error;auto output_size=filesystem::file_size(argv[2],output_error);if(!output_error&&output_size>67108864)return finish(0);ifstream in(argv[1]),out(argv[2]);int n;if(!(in>>n)||n<4||n>100000)return finish(0);
    vector<pair<int,int>>original;original.reserve(2*n);vector<int>degree(n+1);
    for(int v=2,p;v<=n;++v){if(!(in>>p)||p<1||p>=v)return finish(0);original.push_back({p,v});++degree[p];++degree[v];}
    vector<int>leaves;for(int i=1;i<=n;++i)if(degree[i]==1)leaves.push_back(i);
    for(int i=0;i<(int)leaves.size();++i)original.push_back({leaves[i],leaves[(i+1)%leaves.size()]});
    int k;if(!(out>>k)||k<1||k>4*n)return finish(0);
    vector<array<int,4>>bag(k);vector<unsigned char>sz(k);vector<int>occurrences(n+1);
    for(int i=0;i<k;++i){int s;if(!(out>>s)||s<0||s>4)return finish(0);sz[i]=s;for(int j=0;j<s;++j){if(!(out>>bag[i][j]))return finish(0);int x=bag[i][j];if(x<1||x>n)return finish(0);for(int z=0;z<j;++z)if(bag[i][z]==x)return finish(0);++occurrences[x];}}
    for(int i=1;i<=n;++i)if(!occurrences[i])return finish(0);
    vector<pair<int,int>>tree;tree.reserve(k-1);DSU dsu(k);
    for(int i=0,a,b;i<k-1;++i){if(!(out>>a>>b)||a<1||a>k||b<1||b>k||!dsu.join(a-1,b-1))return finish(0);tree.push_back({a-1,b-1});}
    string extra;if(out>>extra)return finish(0);
    vector<int>edge_both(n+1);
    for(auto [a,b]:tree)for(int i=0;i<sz[a];++i)for(int j=0;j<sz[b];++j)if(bag[a][i]==bag[b][j])++edge_both[bag[a][i]];
    for(int i=1;i<=n;++i)if(edge_both[i]!=occurrences[i]-1)return finish(0);
    vector<uint64_t>required,covered;required.reserve(original.size());covered.reserve((size_t)k*6);
    for(auto [a,b]:original)required.push_back(key(a,b));sort(required.begin(),required.end());
    for(int i=0;i<k;++i)for(int a=0;a<sz[i];++a)for(int b=a+1;b<sz[i];++b)covered.push_back(key(bag[i][a],bag[i][b]));
    sort(covered.begin(),covered.end());size_t at=0;
    for(uint64_t e:required){while(at<covered.size()&&covered[at]<e)++at;if(at==covered.size()||covered[at]!=e)return finish(0);}
    double low=60.0*max(0.0,(5.0*n-k)/(2.0*n));if(low<=60)return finish(low);
    return finish(min(100.0,60.0+log(3.0*n/k)));
}
