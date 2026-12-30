#include <bits/stdc++.h>
using namespace std;
struct Node{uint16_t lo,hi,sz,minpos,maxpos;};
double solve(char**v){
 ifstream in(v[1]);int n,q;if(!(in>>n>>q))return 0;
 vector<Node>node(2200001);
 for(int i=1;i<=n;i++){int a;in>>a;node[i]={(uint16_t)a,(uint16_t)a,1,(uint16_t)i,(uint16_t)i};}
 vector<pair<int,int>>req(q);for(auto &p:req)in>>p.first>>p.second;
 if(filesystem::file_size(v[2])>60000000)return 0;
 ifstream out(v[2]);int cnt;if(!(out>>cnt)||cnt<n||cnt>2200000)return 0;
 for(int i=n+1;i<=cnt;i++){
   int u,w;if(!(out>>u>>w)||u<1||w<1||u>=i||w>=i)return 0;
   if(node[u].hi>=node[w].lo)return 0;
   node[i]={node[u].lo,node[w].hi,(uint16_t)(node[u].sz+node[w].sz),min(node[u].minpos,node[w].minpos),max(node[u].maxpos,node[w].maxpos)};
 }
 for(auto [l,r]:req){
   int k;if(!(out>>k)||k<1||k>cnt)return 0;
   if(node[k].sz!=r-l+1||node[k].minpos<l||node[k].maxpos>r)return 0;
 }
 string extra;if(out>>extra)return 0;
 double low=100.0*(1.0-cnt/2200000.0);
 return low<=60?max(0.0,low):min(100.0,60+log(880000.0/cnt));
}
int main(int argc,char**argv){double p=0;try{if(argc>=4)p=solve(argv);}catch(...){}if(!isfinite(p))p=0;cout<<setprecision(12)<<"POINTS "<<clamp(p,0.0,100.0)<<'\n';}
