#include <bits/stdc++.h>
using namespace std;
struct Reader{
 FILE*f;char b[1<<16];int p=0,n=0;
 Reader(const char*path):f(fopen(path,"rb")){}~Reader(){if(f)fclose(f);}
 int get(){if(p==n){n=fread(b,1,sizeof(b),f);p=0;if(!n)return EOF;}return (unsigned char)b[p++];}
 bool integer(int&x){int c;do{c=get();}while(c!=EOF&&isspace(c));if(c==EOF)return false;bool neg=false;if(c=='-'){neg=true;c=get();}if(c<'0'||c>'9')return false;long long v=0;do{v=v*10+c-'0';if(v>INT_MAX)return false;c=get();}while(c>='0'&&c<='9');if(c!=EOF&&!isspace(c))return false;x=neg?-v:v;return true;}
 bool end(){int c;while((c=get())!=EOF)if(!isspace(c))return false;return true;}
};
uint64_t key(int u,int v){if(u>v)swap(u,v);return (uint64_t)u<<32|v;}
struct Bag{int v[4];int n;};
double solve(const char*in,const char*out){
 try{if(filesystem::file_size(out)>50000000)return 0;}catch(...){return 0;}
 Reader I(in),O(out);if(!I.f||!O.f)return 0;
 int n;if(!I.integer(n)||n<4||n>100000)return 0;
 vector<int>par(n+1),children(n+1);
 for(int v=2;v<=n;v++){if(!I.integer(par[v])||par[v]<1||par[v]>=v)return 0;children[par[v]]++;}
 vector<int>leaves;for(int v=2;v<=n;v++)if(!children[v])leaves.push_back(v);
 unordered_map<uint64_t,int> ring;ring.reserve(leaves.size()*2);
 for(int i=0;i<(int)leaves.size();i++)ring[key(leaves[i],leaves[(i+1)%leaves.size()])]=i;
 vector<char>treeCovered(n+1),ringCovered(leaves.size());
 int K;if(!O.integer(K)||K<1||K>4*n)return 0;
 vector<Bag> bags(K);vector<int>occ(n+1),links(n+1);
 for(int i=0;i<K;i++){
  int z;if(!O.integer(z)||z<0||z>4)return 0;
  bags[i].n=z;
  for(int j=0;j<z;j++){
   int v;if(!O.integer(v)||v<1||v>n)return 0;
   for(int h=0;h<j;h++)if(bags[i].v[h]==v)return 0;
   bags[i].v[j]=v;occ[v]++;
  }
  for(int j=0;j<z;j++)for(int h=j+1;h<z;h++){
   int u=bags[i].v[j],v=bags[i].v[h];if(u>v)swap(u,v);
   if(par[v]==u)treeCovered[v]=1;
   auto it=ring.find(key(u,v));if(it!=ring.end()){
    ringCovered[it->second]=1;
    if(leaves.size()==2)ringCovered[1-it->second]=1;
   }
  }
 }
 for(int v=1;v<=n;v++)if(!occ[v]||(v>=2&&!treeCovered[v]))return 0;
 for(char x:ringCovered)if(!x)return 0;
 vector<int>dsu(K),sz(K,1);iota(dsu.begin(),dsu.end(),0);
 auto root=[&](int x){while(dsu[x]!=x){dsu[x]=dsu[dsu[x]];x=dsu[x];}return x;};
 for(int i=0;i<K-1;i++){
  int u,v;if(!O.integer(u)||!O.integer(v)||u<1||u>K||v<1||v>K)return 0;u--;v--;
  int ru=root(u),rv=root(v);if(ru==rv)return 0;if(sz[ru]<sz[rv])swap(ru,rv);dsu[rv]=ru;sz[ru]+=sz[rv];
  for(int j=0;j<bags[u].n;j++)for(int h=0;h<bags[v].n;h++)if(bags[u].v[j]==bags[v].v[h])links[bags[u].v[j]]++;
 }
 if(!O.end())return 0;
 for(int v=1;v<=n;v++)if(links[v]!=occ[v]-1)return 0;
 double low=60*max(0.0,(5.0*n-K)/(2.0*n));
 return low<=60?low:min(100.0,60+log(3.0*n/K));
}
int main(int argc,char**argv){double p=0;if(argc>=3)try{p=solve(argv[1],argv[2]);}catch(...){}cout<<"POINTS "<<setprecision(15)<<p<<'\n';}
