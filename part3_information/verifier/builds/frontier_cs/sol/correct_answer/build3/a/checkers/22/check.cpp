#include "fast.h"
struct DSU{vector<int> p,s;DSU(int n):p(n+1),s(n+1,1){iota(p.begin(),p.end(),0);}int find(int x){while(x!=p[x])x=p[x]=p[p[x]];return x;}bool join(int a,int b){a=find(a);b=find(b);if(a==b)return false;if(s[a]<s[b])swap(a,b);p[b]=a;s[a]+=s[b];return true;}};
int main(int argc,char**argv){
 if(argc!=4){result(0);return 0;}Scan in(argv[1]),out(argv[2]);long long v;if(!in.num(v)){result(0);return 0;}int n=v;if(n<4||n>100000){result(0);return 0;}
 vector<int> deg(n+1);vector<pair<int,int>> original;original.reserve(n*2);
 auto key=[](int a,int b)->uint64_t{if(a>b)swap(a,b);return (uint64_t(a)<<32)|uint32_t(b);};
 unordered_set<uint64_t> roads; roads.reserve(n*3);
 for(int j=2;j<=n;j++){if(!in.num(v)||v<1||v>=j){result(0);return 0;}int p=v;deg[p]++;deg[j]++;roads.insert(key(p,j));}
 vector<int> leaves;for(int j=1;j<=n;j++)if(deg[j]==1)leaves.push_back(j);
 for(int i=0;i<(int)leaves.size();i++)roads.insert(key(leaves[i],leaves[(i+1)%leaves.size()]));
 if(!out.num(v)||v<1||v>4LL*n){result(0);return 0;}int k=v;
 vector<array<int,4>> bags(k+1);vector<unsigned char> sz(k+1);vector<int> occur(n+1),induced(n+1);
 unordered_set<uint64_t> covered;covered.reserve(roads.size()*2);
 for(int i=1;i<=k;i++){
   if(!out.num(v)||v<0||v>4){result(0);return 0;}sz[i]=v;
   for(int t=0;t<sz[i];t++){
      if(!out.num(v)||v<1||v>n){result(0);return 0;}int j=v;
      for(int h=0;h<t;h++)if(bags[i][h]==j){result(0);return 0;}
      bags[i][t]=j;occur[j]++;
   }
   for(int t=0;t<sz[i];t++)for(int h=t+1;h<sz[i];h++){
       auto e=key(bags[i][t],bags[i][h]);if(roads.count(e))covered.insert(e);
   }
 }
 DSU dsu(k);
 for(int i=1;i<k;i++){
   long long a,b;if(!out.num(a)||!out.num(b)||a<1||a>k||b<1||b>k||a==b||!dsu.join(a,b)){result(0);return 0;}
   int u=a,w=b;
   for(int t=0;t<sz[u];t++)for(int h=0;h<sz[w];h++)if(bags[u][t]==bags[w][h])induced[bags[u][t]]++;
 }
 if(!out.end()||covered.size()!=roads.size()){result(0);return 0;}
 for(int j=1;j<=n;j++)if(occur[j]==0||induced[j]!=occur[j]-1){result(0);return 0;}
 double L=60*max(0.,(5.*n-k)/(2.*n));result(minscore(k,3.*n,L));
}
