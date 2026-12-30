#include <bits/stdc++.h>
using namespace std;
struct Solver{
 static constexpr int E=312;
 vector<array<int,4>> cons;vector<int> target,typ;
 vector<vector<int>> around;
 int count=0;long long nodes=0;bool timed=false;
 chrono::steady_clock::time_point start;
 Solver(const vector<string>&g){
   around.assign(E,{});
   auto h=[](int r,int c){return r*12+c;};
   auto v=[](int r,int c){return 156+r*13+c;};
   auto add=[&](array<int,4> a,int d,int t){int id=cons.size();cons.push_back(a);target.push_back(d);typ.push_back(t);for(int e:a)around[e].push_back(id);};
   for(int r=0;r<13;r++)for(int c=0;c<13;c++){
     array<int,4>a={-1,-1,-1,-1};int j=0;
     if(c>0)a[j++]=h(r,c-1);if(c<12)a[j++]=h(r,c);
     if(r>0)a[j++]=v(r-1,c);if(r<12)a[j++]=v(r,c);
     int id=cons.size();cons.push_back(a);target.push_back(2);typ.push_back(0);
     for(int e:a)if(e>=0)around[e].push_back(id);
   }
   for(int r=0;r<12;r++)for(int c=0;c<12;c++)if(g[r][c]!=' ')
     add({h(r,c),h(r+1,c),v(r,c),v(r,c+1)},g[r][c]-'0',1);
   start=chrono::steady_clock::now();
 }
 bool assign(array<int8_t,E>&s,int e,int x,deque<int>&q,vector<char>&inq){
   if(s[e]!=-1)return s[e]==x;
   s[e]=x;for(int id:around[e])if(!inq[id])q.push_back(id),inq[id]=1;
   return true;
 }
 bool propagate(array<int8_t,E>&s){
   deque<int>q;vector<char>inq(cons.size(),1);for(int i=0;i<(int)cons.size();i++)q.push_back(i);
   while(!q.empty()){
     int id=q.front();q.pop_front();inq[id]=0;int ones=0,unk=0;array<int,4>unknown;
     for(int e:cons[id])if(e>=0){if(s[e]==1)ones++;else if(s[e]==-1)unknown[unk++]=e;}
     if(typ[id]){
       int d=target[id];if(ones>d||ones+unk<d)return false;
       if(ones==d||ones+unk==d){int x=ones==d?0:1;for(int j=0;j<unk;j++)if(!assign(s,unknown[j],x,q,inq))return false;}
     }else{
       if(ones>2||ones==1&&unk==0)return false;
       if(ones==2||ones==0&&unk==1||ones==1&&unk==1){
         int x=ones==1?1:0;for(int j=0;j<unk;j++)if(!assign(s,unknown[j],x,q,inq))return false;
       }
     }
   }
   return true;
 }
 int cycle_status(const array<int8_t,E>&s){
   int p[169];iota(p,p+169,0);auto root=[&](int a){while(p[a]!=a)a=p[a]=p[p[a]];return a;};
   int selected=0;bool cycle=false;
   for(int e=0;e<E;e++)if(s[e]==1){
     int a,b;if(e<156){a=(e/12)*13+e%12;b=a+1;}
     else{int t=e-156;a=(t/13)*13+t%13;b=a+13;}
     a=root(a);b=root(b);if(a==b)cycle=true;else p[a]=b;selected++;
   }
   if(!cycle)return 0;
   int r=-1;for(int e=0;e<E;e++)if(s[e]==1){int a=e<156?(e/12)*13+e%12:((e-156)/13)*13+(e-156)%13;a=root(a);if(r<0)r=a;else if(r!=a)return -1;}
   // A closed component cannot be extended; all remaining edges must be zero.
   for(int id=0;id<(int)cons.size();id++)if(typ[id]){
     int ones=0;for(int e:cons[id])if(s[e]==1)ones++;
     if(ones!=target[id])return -1;
   }
   return 1;
 }
 void dfs(array<int8_t,E> s){
   if(count>=6||timed)return;
   if((++nodes&1023)==0&&chrono::duration<double>(chrono::steady_clock::now()-start).count()>8.0){timed=true;return;}
   if(!propagate(s))return;
   int st=cycle_status(s);if(st==1){count++;return;}if(st<0)return;
   int best=-1,score=-1;
   for(int e=0;e<E;e++)if(s[e]==-1){
      int sc=0;for(int id:around[e])if(typ[id]){sc+=10;int u=0;for(int x:cons[id])if(s[x]==-1)u++;sc+=4-u;}
      if(sc>score){score=sc;best=e;}
   }
   if(best<0)return;
   s[best]=1;dfs(s);s[best]=0;dfs(s);
 }
 int solve(){array<int8_t,E>s;s.fill(-1);dfs(s);return timed?-1:count;}
};
double solve(char**v){
 ifstream in(v[1]);int type;if(!(in>>type)||type<0||type>1)return 0;
 if(filesystem::file_size(v[2])>1000)return 0;
 const vector<string>templ={"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ","? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????","? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
 ifstream out(v[2]);vector<string>g(12);int ones=0;
 for(int r=0;r<12;r++){
   if(!getline(out,g[r]))return 0;if(!g[r].empty()&&g[r].back()=='\r')g[r].pop_back();
   if(g[r].size()!=12)return 0;
   for(int c=0;c<12;c++){
     if(templ[r][c]==' '){if(g[r][c]!=' ')return 0;}
     else{if(g[r][c]<'0'+type||g[r][c]>'3')return 0;if(g[r][c]=='1')ones++;}
   }
 }
 string extra;if(getline(out,extra))return 0;
 Solver solver(g);int c=solver.solve();if(c<0)return 0;
 double u=ones/56.0,L;
 if(c==0)return 0;if(c>=6)L=1+9*u;else if(c==5)L=10+10*u;else if(c==4)L=20+10*u;else if(c==3)L=30+10*u;else if(c==2)L=40+10*u;else L=50+50*u;
 if(c!=1||L<=60)return L;
 int E=56-ones;if(E==0)return 100;
 return min(100.0,60+log(44.8/E));
}
int main(int argc,char**argv){double p=0;try{if(argc>=4)p=solve(argv);}catch(...){}if(!isfinite(p))p=0;cout<<setprecision(12)<<"POINTS "<<clamp(p,0.0,100.0)<<'\n';}
