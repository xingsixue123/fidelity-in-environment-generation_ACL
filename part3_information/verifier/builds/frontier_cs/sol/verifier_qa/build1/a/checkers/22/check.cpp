#include "../common.hpp"
static uint64_t key(int a,int b){if(a>b)swap(a,b);return (uint64_t(a)<<17)|uint64_t(b);}
struct DSU{vector<int> p,s;DSU(int n):p(n+1),s(n+1,1){iota(p.begin(),p.end(),0);}int root(int x){while(p[x]!=x)x=p[x]=p[p[x]];return x;}bool join(int a,int b){a=root(a);b=root(b);if(a==b)return false;if(s[a]<s[b])swap(a,b);p[b]=a;s[a]+=s[b];return true;}};
int main(int argc,char**argv){ios::sync_with_stdio(false);cin.tie(nullptr);double ans=0;
try{if(argc<3)throw 1;Scanner in(argv[1]),out(argv[2],32000000);long long t;if(!in.next(t))throw 1;int N=t;vector<int> deg(N+1);unordered_set<uint64_t> roads;roads.reserve(3*N);for(int i=2;i<=N;i++){if(!in.next(t))throw 1;int p=t;roads.insert(key(i,p));deg[i]++;deg[p]++;}vector<int> leaves;for(int i=1;i<=N;i++)if(deg[i]==1)leaves.push_back(i);for(int i=0;i<(int)leaves.size();i++)roads.insert(key(leaves[i],leaves[(i+1)%leaves.size()]));
if(!out.next(t)||t<1||t>4LL*N)throw 1;int K=t;vector<array<int,4>> bag(K+1);vector<int> bs(K+1),occ(N+1),shared(N+1);
for(int i=1;i<=K;i++){if(!out.next(t)||t<0||t>1000000)throw 1;int sz=t;vector<int> v;v.reserve(min(sz,100));for(int j=0;j<sz;j++){if(!out.next(t)||t<1||t>N)throw 1;v.push_back(t);}sort(v.begin(),v.end());v.erase(unique(v.begin(),v.end()),v.end());if(v.size()>4)throw 1;bs[i]=v.size();for(int j=0;j<bs[i];j++){bag[i][j]=v[j];occ[v[j]]++;}for(int a=0;a<bs[i];a++)for(int b=a+1;b<bs[i];b++)roads.erase(key(v[a],v[b]));}
if(!roads.empty())throw 1;DSU dsu(K);for(int e=0;e<K-1;e++){long long aa,bb;if(!out.next(aa)||!out.next(bb)||aa<1||aa>K||bb<1||bb>K||!dsu.join(aa,bb))throw 1;int a=aa,b=bb;int x=0,y=0;while(x<bs[a]&&y<bs[b]){if(bag[a][x]==bag[b][y]){shared[bag[a][x]]++;x++;y++;}else if(bag[a][x]<bag[b][y])x++;else y++;}}
if(!out.end())throw 1;for(int j=1;j<=N;j++)if(occ[j]==0||shared[j]!=occ[j]-1)throw 1;double low=60*max(0.0,(5.0*N-K)/(2.0*N));ans=minscore(K,3.0*N,low);
}catch(...){ans=0;}result(ans);}
