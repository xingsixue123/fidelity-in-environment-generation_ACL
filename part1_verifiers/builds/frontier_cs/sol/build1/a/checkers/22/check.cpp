#include <bits/stdc++.h>
using namespace std;
struct DSU { vector<int> p,s; DSU(int n):p(n+1),s(n+1,1){iota(p.begin(),p.end(),0);} int get(int x){while(p[x]!=x)x=p[x]=p[p[x]];return x;} bool join(int a,int b){a=get(a);b=get(b);if(a==b)return false;if(s[a]<s[b])swap(a,b);p[b]=a;s[a]+=s[b];return true;} };
static uint64_t key(int a,int b){if(a>b)swap(a,b);return (uint64_t(a)<<32)|uint32_t(b);}
double solve(char**v){
 ifstream in(v[1]);int n;if(!(in>>n)||n<1)return 0;
 vector<int> par(n+1),deg(n+1);unordered_set<uint64_t> need;need.reserve(3*n);
 for(int i=2;i<=n;i++){in>>par[i];deg[i]++;deg[par[i]]++;need.insert(key(i,par[i]));}
 vector<int> leaf;for(int i=2;i<=n;i++)if(deg[i]==1)leaf.push_back(i);
 for(int i=0;i<(int)leaf.size();i++)need.insert(key(leaf[i],leaf[(i+1)%leaf.size()]));
 if(filesystem::file_size(v[2])>30000000)return 0;
 ifstream out(v[2]);int k;if(!(out>>k)||k<1||k>4*n)return 0;
 vector<array<int,4>> bag(k+1);vector<int> len(k+1),occ(n+1),shared(n+1);
 for(int i=1;i<=k;i++){
   int c;if(!(out>>c)||c<0||c>4)return 0;len[i]=c;
   for(int j=0;j<c;j++){int x;if(!(out>>x)||x<1||x>n)return 0;for(int h=0;h<j;h++)if(bag[i][h]==x)return 0;bag[i][j]=x;occ[x]++;}
   for(int a=0;a<c;a++)for(int b=a+1;b<c;b++)need.erase(key(bag[i][a],bag[i][b]));
 }
 if(!need.empty())return 0;
 DSU d(k);
 for(int i=1;i<k;i++){
   int a,b;if(!(out>>a>>b)||a<1||a>k||b<1||b>k||!d.join(a,b))return 0;
   for(int x=0;x<len[a];x++)for(int y=0;y<len[b];y++)if(bag[a][x]==bag[b][y])shared[bag[a][x]]++;
 }
 string extra;if(out>>extra)return 0;
 for(int j=1;j<=n;j++)if(occ[j]<1||shared[j]!=occ[j]-1)return 0;
 double low=60.0*max(0.0,(5.0*n-k)/(2.0*n));
 return low<=60?low:min(100.0,60+log(3.0*n/k));
}
int main(int argc,char**argv){double p=0;try{if(argc>=4)p=solve(argv);}catch(...){}if(!isfinite(p))p=0;cout<<setprecision(12)<<"POINTS "<<clamp(p,0.0,100.0)<<'\n';}
