#include <bits/stdc++.h>
using namespace std;
struct Con {array<int,4> e; int allowed;};
vector<Con> cons;vector<array<int,2>> edge_ends;vector<vector<int>> incident;int solutions=0;bool timeout=false;uint64_t nodes=0;chrono::steady_clock::time_point start;
const char* tmpl[12]={"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ","? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????","? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
int h(int r,int c){return r*12+c;}int v(int r,int c){return 156+r*13+c;}
void addcon(array<int,4> es,int mask){int id=cons.size();cons.push_back({es,mask});for(int e:es)incident[e].push_back(id);}
bool propagate(vector<int8_t>&a){
 deque<int> q;vector<char> queued(cons.size(),1);for(int i=0;i<(int)cons.size();i++)q.push_back(i);
 while(!q.empty()){
  int ci=q.front();q.pop_front();queued[ci]=0;auto &c=cons[ci];
  int ones=0,unknown=0;array<int,4> ue;
  for(int e:c.e){if(a[e]==1)ones++;else if(a[e]<0)ue[unknown++]=e;}
  int feasible=0,andmask=15,ormask=0;
  for(int bits=0;bits<(1<<unknown);bits++)if(c.allowed&(1<<(ones+__builtin_popcount((unsigned)bits)))){feasible++;andmask&=bits;ormask|=bits;}
  if(!feasible)return false;
  for(int j=0;j<unknown;j++)if((andmask&(1<<j))||( !(ormask&(1<<j)))){
    int e=ue[j],value=(andmask>>j)&1;if(a[e]>=0){if(a[e]!=value)return false;continue;}
    a[e]=value;for(int nx:incident[e])if(!queued[nx]){q.push_back(nx);queued[nx]=1;}
  }
 }
 return true;
}
bool cycle_status(const vector<int8_t>&a,int &selected){
 int p[169],sz[169];iota(p,p+169,0);fill(sz,sz+169,1);selected=0;bool cycle=false;
 auto find=[&](int x){while(x!=p[x])x=p[x]=p[p[x]];return x;};
 for(int e=0;e<312;e++)if(a[e]==1){selected++;int u=find(edge_ends[e][0]),w=find(edge_ends[e][1]);if(u==w)cycle=true;else{if(sz[u]<sz[w])swap(u,w);p[w]=u;sz[u]+=sz[w];}}
 if(!cycle)return false;
 // With vertex degrees restricted to 0 or 2, a cycle is a complete component.
 int root=-1;for(int e=0;e<312;e++)if(a[e]==1){int r=find(edge_ends[e][0]);if(root<0)root=r;else if(root!=r)return true;}
 for(auto &c:cons){int ones=0;for(int e:c.e)if(a[e]==1)ones++;if(!(c.allowed&(1<<ones)))return true;}
 solutions++;return true;
}
void dfs(vector<int8_t>a,int depth){
 if(solutions>=6||timeout)return;
 if(((++nodes)&1023)==0&&chrono::duration<double>(chrono::steady_clock::now()-start).count()>8.0){timeout=true;return;}
 if(!propagate(a))return;
 int selected=0;if(cycle_status(a,selected))return;
 int choice=-1,best=-100000;
 for(int e=0;e<312;e++)if(a[e]<0){
   int merit=0;
   for(int ci:incident[e]){
      auto &c=cons[ci];int ones=0,unknown=0;
      for(int x:c.e){if(a[x]==1)ones++;else if(a[x]<0)unknown++;}
      if(c.allowed==(1<<0)||(c.allowed==(1<<1))||(c.allowed==(1<<2))||(c.allowed==(1<<3))||(c.allowed==(1<<4)))merit+=12+4*(4-unknown);
      if(ones)merit+=24;
   }
   if(merit>best){best=merit;choice=e;}
 }
 if(choice<0)return;
 a[choice]=1;dfs(a,depth+1);a[choice]=0;dfs(a,depth+1);
}
int main(int argc,char**argv){
 auto bad=[](){puts("POINTS 0");return 0;};if(argc!=4)return bad();
 ifstream in(argv[1]);int task;if(!(in>>task)||(task!=0&&task!=1))return bad();
 ifstream f(argv[2],ios::binary);if(!f)return bad();f.seekg(0,ios::end);if(f.tellg()>2000)return bad();f.seekg(0);vector<string> lines;string line;while(getline(f,line)){if(!line.empty()&&line.back()=='\r')line.pop_back();lines.push_back(line);if(lines.size()>12)return bad();}
 if(lines.size()!=12)return bad();int ones=0;
 for(int r=0;r<12;r++){if(lines[r].size()!=12)return bad();for(int c=0;c<12;c++){
   char ch=lines[r][c];if(tmpl[r][c]=='?'){if(ch<'0'+task||ch>'3')return bad();ones+=ch=='1';}else if(ch!=' ')return bad();
 }}
 edge_ends.resize(312);incident.resize(313);
 for(int r=0;r<=12;r++)for(int c=0;c<12;c++)edge_ends[h(r,c)]={r*13+c,r*13+c+1};
 for(int r=0;r<12;r++)for(int c=0;c<=12;c++)edge_ends[v(r,c)]={r*13+c,(r+1)*13+c};
 for(int r=0;r<=12;r++)for(int c=0;c<=12;c++){
   array<int,4> es={-1,-1,-1,-1};int t=0;if(r>0)es[t++]=v(r-1,c);if(r<12)es[t++]=v(r,c);if(c>0)es[t++]=h(r,c-1);if(c<12)es[t++]=h(r,c);
   // Boundary vertices have fewer than 4 incident edges. Pad with fixed zero edges by adding extra variables.
   while(t<4)es[t++]=312;
   addcon(es,(1<<0)|(1<<2));
 }
 for(int r=0;r<12;r++)for(int c=0;c<12;c++)if(tmpl[r][c]=='?'){
   array<int,4> es={h(r,c),h(r+1,c),v(r,c),v(r,c+1)};
   addcon(es,1<<(lines[r][c]-'0'));
 }
 vector<int8_t> a(313,-1);a[312]=0;start=chrono::steady_clock::now();dfs(a,0);
 if(timeout)return bad();int c=solutions;double u=ones/56.,L=0;
 if(c==0)L=0;else if(c>=6)L=1+9*u;else if(c==5)L=10+10*u;else if(c==4)L=20+10*u;else if(c==3)L=30+10*u;else if(c==2)L=40+10*u;else L=50+50*u;
 if(c==1){double E=56-ones;if(E==0)L=100;else if(L>60)L=min(100.,60+log(44.8/E));}
 printf("POINTS %.12f\n",max(0.,min(100.,L)));
}
