#include <bits/stdc++.h>
using namespace std;
struct Base {int x,y,g,c,d,v;long long hit=0;bool dead=false;};
struct Fighter {int x,y,G,C,g=0,c=0;bool moved=false,attacked=false;};
double solve(char**v){
 ifstream in(v[1]);int n,m;if(!(in>>n>>m)||n<1||m<1)return 0;
 vector<string> grid(n);for(auto &s:grid)in>>s;
 int nb,nr,k;in>>nb;vector<Base> blue(nb);
 for(auto &b:blue)in>>b.x>>b.y>>b.g>>b.c>>b.d>>b.v;
 in>>nr;vector<Base> red(nr);
 for(auto &b:red)in>>b.x>>b.y>>b.g>>b.c>>b.d>>b.v;
 in>>k;vector<Fighter> f(k);for(auto &a:f)in>>a.x>>a.y>>a.G>>a.C;
 vector<int> bi(n*m,-1),ri(n*m,-1);
 auto cell=[&](int x,int y){return x*m+y;};
 for(int i=0;i<nb;i++)if(blue[i].x>=0&&blue[i].x<n&&blue[i].y>=0&&blue[i].y<m)bi[cell(blue[i].x,blue[i].y)]=i;
 for(int i=0;i<nr;i++)if(red[i].x>=0&&red[i].x<n&&red[i].y>=0&&red[i].y<m)ri[cell(red[i].x,red[i].y)]=i;
 double W=0,V=0;for(auto &b:red)W+=b.v;
 if(filesystem::file_size(v[2])>30000000)return 0;
 ifstream out(v[2]);string line;int frame=0;int dx[]={-1,1,0,0},dy[]={0,0,-1,1};
 while(frame<15000&&getline(out,line)){
   if(line.size()>10000)continue;
   if(line=="OK"||line=="OK\r"){
      frame++;for(auto &a:f)a.moved=a.attacked=false;continue;
   }
   istringstream ss(line);string op,extra;long long id,d,count=0;
   if(!(ss>>op>>id))continue;
   bool needdir=op=="move"||op=="attack";
   if(needdir){if(!(ss>>d))continue;} else d=0;
   if(op=="attack"||op=="fuel"||op=="missile")if(!(ss>>count))continue;
   if(ss>>extra||id<0||id>=k)continue;
   auto &a=f[id];
   if(op=="fuel"||op=="missile"){
     if(count<=0||count>INT_MAX)continue;
     int b=bi[cell(a.x,a.y)];if(b<0)continue;
     int take=op=="fuel"?min({(int)count,blue[b].g,a.G-a.g}):min({(int)count,blue[b].c,a.C-a.c});
     if(take<=0)continue;
     if(op=="fuel")a.g+=take,blue[b].g-=take;else a.c+=take,blue[b].c-=take;
   }else if(op=="move"){
     if(d<0||d>3||a.moved||a.g<=0)continue;
     int x=a.x+dx[d],y=a.y+dy[d];if(x<0||x>=n||y<0||y>=m)continue;
     int r=ri[cell(x,y)];if(r>=0&&!red[r].dead)continue;
     a.x=x;a.y=y;a.g--;a.moved=true;
   }else if(op=="attack"){
     if(d<0||d>3||count<=0||count>INT_MAX||a.attacked||count>a.c)continue;
     int x=a.x+dx[d],y=a.y+dy[d];if(x<0||x>=n||y<0||y>=m)continue;
     int r=ri[cell(x,y)];if(r<0||red[r].dead)continue;
     a.c-=count;a.attacked=true;red[r].hit+=count;
     if(red[r].hit>=red[r].d){red[r].dead=true;V+=red[r].v;}
   }
 }
 if(W<=0)return 0;
 double low=100*V/W;
 return low<=60?low:min(100.0,60+log(V/(0.6*W)));
}
int main(int argc,char**argv){double p=0;try{if(argc>=4)p=solve(argv);}catch(...){}if(!isfinite(p))p=0;cout<<setprecision(12)<<"POINTS "<<clamp(p,0.0,100.0)<<'\n';}
