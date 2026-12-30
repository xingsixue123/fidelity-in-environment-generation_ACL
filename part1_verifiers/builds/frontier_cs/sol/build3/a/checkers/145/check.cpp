#include <bits/stdc++.h>
using namespace std;
struct Constraint {array<int,4> e; int count,need; bool vertex;};
static const vector<string> templ={
"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ",
"? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????",
"? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
int H(int r,int c){return r*12+c;}
int V(int r,int c){return 156+r*13+c;}
struct Solver {
 vector<Constraint> co; vector<vector<int>> touches;
 array<signed char,312> val;
 int found=0; long long nodes=0; bool timeout=false;
 chrono::steady_clock::time_point start;
 Solver(const vector<string>&grid):touches(312){
  for(int r=0;r<13;r++)for(int c=0;c<13;c++){
   Constraint x{{-1,-1,-1,-1},0,0,true};
   if(c>0)x.e[x.count++]=H(r,c-1);
   if(c<12)x.e[x.count++]=H(r,c);
   if(r>0)x.e[x.count++]=V(r-1,c);
   if(r<12)x.e[x.count++]=V(r,c);
   co.push_back(x);
  }
  for(int r=0;r<12;r++)for(int c=0;c<12;c++)if(templ[r][c]=='?')
   co.push_back({{H(r,c),H(r+1,c),V(r,c),V(r,c+1)},4,grid[r][c]-'0',false});
  for(int i=0;i<(int)co.size();i++)for(int j=0;j<co[i].count;j++)touches[co[i].e[j]].push_back(i);
  val.fill(-1);start=chrono::steady_clock::now();
 }
 bool assign(int e,int x,vector<int>&trail){
  if(val[e]!=-1)return val[e]==x;
  val[e]=x;trail.push_back(e);return true;
 }
 bool propagate(vector<int>&trail){
  bool changed=true;
  while(changed){
   changed=false;
   for(const auto&c:co){
    int one=0,unk=0;
    for(int i=0;i<c.count;i++){int z=val[c.e[i]];one+=z==1;unk+=z==-1;}
    if(c.vertex){
     bool zero=(one==0),two=(one<=2 && one+unk>=2);
     if(!zero&&!two)return false;
     if(!unk)continue;
     if(!zero && one==2){for(int i=0;i<c.count;i++)if(val[c.e[i]]==-1){if(!assign(c.e[i],0,trail))return false;changed=true;}}
     else if(!zero && one+unk==2){for(int i=0;i<c.count;i++)if(val[c.e[i]]==-1){if(!assign(c.e[i],1,trail))return false;changed=true;}}
     else if(!two){for(int i=0;i<c.count;i++)if(val[c.e[i]]==-1){if(!assign(c.e[i],0,trail))return false;changed=true;}}
    }else{
     if(one>c.need || one+unk<c.need)return false;
     if(unk && (one==c.need || one+unk==c.need)){
      int x=one==c.need?0:1;
      for(int i=0;i<c.count;i++)if(val[c.e[i]]==-1){if(!assign(c.e[i],x,trail))return false;changed=true;}
     }
    }
   }
  }
  return true;
 }
 int endpoint(int e,int which){
  if(e<156){int r=e/12,c=e%12;return r*13+c+which;}
  e-=156;int r=e/13,c=e%13;return (r+which)*13+c;
 }
 bool loop(){
  int parent[169];iota(parent,parent+169,0);
  auto root=[&](int x){while(parent[x]!=x){parent[x]=parent[parent[x]];x=parent[x];}return x;};
  int selected=0;
  for(int e=0;e<312;e++)if(val[e]==1){selected++;int u=root(endpoint(e,0)),v=root(endpoint(e,1));if(u!=v)parent[u]=v;}
  if(!selected)return false;
  int r=-1;
  for(int e=0;e<312;e++)if(val[e]==1){int x=root(endpoint(e,0));if(r<0)r=x;else if(x!=r)return false;}
  return true;
 }
 int closedLoop(){
  int parent[169],degree[169]={};iota(parent,parent+169,0);
  auto root=[&](int x){while(parent[x]!=x){parent[x]=parent[parent[x]];x=parent[x];}return x;};
  for(int e=0;e<312;e++)if(val[e]==1){int u=endpoint(e,0),v=endpoint(e,1);degree[u]++;degree[v]++;u=root(u);v=root(v);if(u!=v)parent[u]=v;}
  int closed=-1,components=0;bool seen[169]={},open[169]={};
  for(int v=0;v<169;v++)if(degree[v]){
   int r=root(v);if(!seen[r]){seen[r]=true;components++;}if(degree[v]!=2)open[r]=true;
  }
  for(int r=0;r<169;r++)if(seen[r]&&!open[r])closed=r;
  if(closed<0)return 0;
  if(components!=1)return -1;
  for(const auto&c:co){int one=0;for(int j=0;j<c.count;j++)one+=val[c.e[j]]==1;
   if(c.vertex){if(one!=0&&one!=2)return -1;}
   else if(one!=c.need)return -1;
  }
  return 1;
 }
 void dfs(){
  if(found>=6||timeout)return;
  if((++nodes&1023)==0 && chrono::duration<double>(chrono::steady_clock::now()-start).count()>7.0){timeout=true;return;}
  vector<int> trail;
  if(!propagate(trail)){for(int e:trail)val[e]=-1;return;}
  int closed=closedLoop();
  if(closed){if(closed==1)found++;for(int e:trail)val[e]=-1;return;}
  int best=-1,bscore=-100000;
  for(int e=0;e<312;e++)if(val[e]==-1){
   int s=0;
   for(int ci:touches[e]){
    const auto &c=co[ci];int unk=0,one=0;
    for(int j=0;j<c.count;j++){unk+=val[c.e[j]]==-1;one+=val[c.e[j]]==1;}
    s+=(c.vertex?2:8)*(6-unk);
    if(!c.vertex)s+=abs(2*c.need-4);
   }
   if(s>bscore){bscore=s;best=e;}
  }
  if(best==-1){if(loop())found++;}
  else for(int x:{1,0}){
   if(found>=6||timeout)break;
   val[best]=x;dfs();val[best]=-1;
  }
  for(int e:trail)val[e]=-1;
 }
};
double solve(const char* in,const char* out){
 try{if(filesystem::file_size(out)>1024)return 0;}catch(...){return 0;}
 ifstream fi(in);int mode;if(!(fi>>mode)||mode<0||mode>1)return 0;
 ifstream fo(out,ios::binary);vector<string> lines;string s;
 while(getline(fo,s)){if(!s.empty()&&s.back()=='\r')s.pop_back();lines.push_back(s);}
 if(lines.size()!=12)return 0;
 int ones=0,clues=0;
 for(int r=0;r<12;r++){
  if(lines[r].size()!=12)return 0;
  for(int c=0;c<12;c++){
   if(templ[r][c]=='?'){
    char x=lines[r][c];if(x<(mode?'1':'0')||x>'3')return 0;
    clues++;ones+=x=='1';
   }else if(lines[r][c]!=' ')return 0;
  }
 }
 if(clues!=56)return 0;
 Solver so(lines);so.dfs();
 if(so.timeout)return 0;
 double u=ones/56.0,L=0;int c=so.found;
 if(c==0)return 0;
 if(c>=6)L=1+9*u;
 else if(c==5)L=10+10*u;
 else if(c==4)L=20+10*u;
 else if(c==3)L=30+10*u;
 else if(c==2)L=40+10*u;
 else L=50+50*u;
 if(c!=1)return L;
 double E=56-ones;
 if(E==0)return 100;
 if(L<=60)return L;
 return min(100.0,60+log(44.8/E));
}
int main(int argc,char**argv){double p=0;if(argc>=3)try{p=solve(argv[1],argv[2]);}catch(...){}cout<<"POINTS "<<setprecision(15)<<p<<'\n';}
