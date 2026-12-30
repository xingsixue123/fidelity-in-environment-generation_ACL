#include "common.h"
struct Constraint{vector<int> e;int clue;};
struct Solver{
 static const int E=312,V=169;vector<Constraint> cs;array<vector<int>,E> incident;array<int,E> a;array<pair<int,int>,E> ends;vector<int> trail;int solutions=0;uint64_t nodes=0;clock_t start=clock();
 Solver(const vector<string>&g){
  a.fill(-1);vector<vector<int>> vert(V);
  for(int r=0;r<=12;r++)for(int c=0;c<12;c++){int e=r*12+c;ends[e]={r*13+c,r*13+c+1};}
  for(int r=0;r<12;r++)for(int c=0;c<=12;c++){int e=156+r*13+c;ends[e]={r*13+c,(r+1)*13+c};}
  for(int e=0;e<E;e++){vert[ends[e].first].push_back(e);vert[ends[e].second].push_back(e);}
  for(auto v:vert)cs.push_back({v,-1});
  for(int r=0;r<12;r++)for(int c=0;c<12;c++)if(g[r][c]!=' ')cs.push_back({{r*12+c,(r+1)*12+c,156+r*13+c,156+r*13+c+1},g[r][c]-'0'});
  for(int i=0;i<(int)cs.size();i++)for(int e:cs[i].e)incident[e].push_back(i);
 }
 bool setedge(int e,int v,vector<int>&queue){if(a[e]!=-1)return a[e]==v;a[e]=v;trail.push_back(e);for(int c:incident[e])queue.push_back(c);return true;}
 bool propagate(vector<int>&queue){
  for(;;){
   for(size_t qi=0;qi<queue.size();qi++){
    auto &c=cs[queue[qi]];int yes=0,unk=0;for(int e:c.e){yes+=a[e]==1;unk+=a[e]==-1;}
    int low,high;if(c.clue>=0){low=high=c.clue;}else{if(yes>2||yes==1&&unk==0)return false;low=yes?2:0;high=yes+unk>=2?2:0;}
    if(yes>high||yes+unk<low)return false;
    if(unk&&(yes==high||yes+unk==low)){int v=yes==high?0:1;for(int e:c.e)if(a[e]==-1&&!setedge(e,v,queue))return false;}
   }
   queue.clear();DSU d(V);int active=0;bool cycle=false;
   for(int e=0;e<E;e++)if(a[e]==1){++active;if(!d.join(ends[e].first,ends[e].second))cycle=true;}
   if(cycle){int root=-1;for(int e=0;e<E;e++)if(a[e]==1){int r=d.find(ends[e].first);if(root<0)root=r;else if(root!=r)return false;}
    for(int e=0;e<E;e++)if(a[e]==-1)setedge(e,0,queue);
   }else{
    // Closing a path is forbidden if selected edges exist outside that path.
    vector<int> edgecount(V);for(int e=0;e<E;e++)if(a[e]==1)++edgecount[d.find(ends[e].first)];
    for(int e=0;e<E;e++)if(a[e]==-1){int u=d.find(ends[e].first),v=d.find(ends[e].second);if(u==v&&edgecount[u]<active)setedge(e,0,queue);}
   }
   if(!queue.empty())continue;
   if(active){DSU possible(V);for(int e=0;e<E;e++)if(a[e]!=0)possible.join(ends[e].first,ends[e].second);int root=-1;for(int e=0;e<E;e++)if(a[e]==1){int r=possible.find(ends[e].first);if(root<0)root=r;else if(root!=r)return false;}}
   return true;
  }
 }
 void dfs(vector<int> queue){
  if(solutions>=6)return;if((++nodes&1023)==0)require((double)(clock()-start)/CLOCKS_PER_SEC<8.5);
  size_t save=trail.size();if(propagate(queue)){
   int best=-1;double weight=-1;
   for(int e=0;e<E;e++)if(a[e]==-1){double w=0;for(int ci:incident[e]){auto &c=cs[ci];int u=0,y=0;for(int j:c.e){u+=a[j]==-1;y+=a[j]==1;}w+=(c.clue>=0?6.:y?4.:1.)/(u*u);}if(w>weight){weight=w;best=e;}}
   if(best<0){if(find(a.begin(),a.end(),1)!=a.end())++solutions;}
   else for(int v:{1,0}){size_t before=trail.size();vector<int> q;setedge(best,v,q);dfs(q);while(trail.size()>before){a[trail.back()]=-1;trail.pop_back();}if(solutions>=6)break;}
  }
  while(trail.size()>save){a[trail.back()]=-1;trail.pop_back();}
 }
 int solve(){vector<int> q(cs.size());iota(q.begin(),q.end(),0);dfs(q);return solutions;}
};
int main(int argc,char**argv){return guarded(argc,argv,[](char**a)->long double{
 Reader in(a[1]),out(a[2],1024);int mode=in.integer(0,1);vector<string> mask={"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ","? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????","? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "},g(12);int ones=0;
 for(int r=0;r<12;r++){require(out.line(g[r],12));require(g[r].size()==12);for(int c=0;c<12;c++){if(mask[r][c]==' ')require(g[r][c]==' ');else{require(g[r][c]>='0'+mode&&g[r][c]<='3');ones+=g[r][c]=='1';}}}
 require(out.get()==-1);int count=Solver(g).solve();long double u=ones/56.L;if(count==0)return 0;if(count>=6)return 1+9*u;if(count>1)return (6-count)*10+10*u;return score_min(56-ones,44.8L,50+50*u);
 });}
