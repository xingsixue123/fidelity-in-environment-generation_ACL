#include "common.h"
struct Base{int x,y;long long fuel,missiles,defense,value;bool dead=false;};
struct Fighter{int x,y;long long G,C,g=0,c=0;bool moved=false;};
int main(int argc,char**argv){return guarded(argc,argv,[](char**a)->long double{
 Reader in(a[1]),out(a[2]);int n=in.integer(1,200),m=in.integer(1,200);vector<string> grid(n);for(auto &s:grid){s=in.token(200);require((int)s.size()==m);}
 vector<int> blue(n*m,-1),red(n*m,-1);vector<Base> bases[2];long long W=0,V=0;
 for(int side=0;side<2;side++){int c=in.integer(0,n*m);for(int i=0;i<c;i++){Base b;b.x=in.integer(0,n-1);b.y=in.integer(0,m-1);b.fuel=in.integer(0,1000000000);b.missiles=in.integer(0,1000000000);b.defense=in.integer(0,1000000000);b.value=in.integer(0,1000000000);(side?red:blue)[b.x*m+b.y]=i;bases[side].push_back(b);if(side)W+=b.value;}}
 int k=in.integer(1,10);vector<Fighter> f(k);for(auto &v:f){v.x=in.integer(0,n-1);v.y=in.integer(0,m-1);v.G=in.integer(1,1000);v.C=in.integer(1,1000);}
 int dx[]={-1,1,0,0},dy[]={0,0,-1,1},frame=0;string line;
 // A very long malformed line is skipped, without invalidating earlier actions.
 auto nextline=[&](){line.clear();int c=out.get();if(c==-1)return false;bool longline=false;while(c!=-1&&c!='\n'){if(line.size()<256)line+=(char)c;else longline=true;c=out.get();}if(longline)line.clear();return true;};
 try{while(frame<15000&&nextline()){
  istringstream ss(line);string cmd,extra;if(!(ss>>cmd))continue;
  if(cmd=="OK"){if(ss>>extra)continue;++frame;for(auto &v:f)v.moved=false;continue;}
  long long id,dir=0,count=0;if(!(ss>>id)||id<0||id>=k)continue;
  if(cmd=="move"){if(!(ss>>dir))continue;}else if(cmd=="attack"){if(!(ss>>dir>>count))continue;}else if(cmd=="fuel"||cmd=="missile"){if(!(ss>>count))continue;}else continue;
  if(ss>>extra)continue;auto &v=f[id];
  if(cmd=="fuel"||cmd=="missile"){
   int idx=blue[v.x*m+v.y];if(idx<0||count<0)continue;auto &b=bases[0][idx];
   if(cmd=="fuel"){long long take=min({count,b.fuel,v.G-v.g});v.g+=take;b.fuel-=take;}else{long long take=min({count,b.missiles,v.C-v.c});v.c+=take;b.missiles-=take;}continue;
  }
  if(dir<0||dir>3)continue;int x=v.x+dx[dir],y=v.y+dy[dir];if(x<0||x>=n||y<0||y>=m)continue;int ri=red[x*m+y];
  if(cmd=="move"){if(v.moved||v.g<1||(ri>=0&&!bases[1][ri].dead))continue;--v.g;v.x=x;v.y=y;v.moved=true;}
  else{if(count<0||count>v.c||ri<0||bases[1][ri].dead)continue;v.c-=count;auto &b=bases[1][ri];b.defense-=count;if(b.defense<=0){b.dead=true;V+=b.value;}}
 }}catch(Invalid&){/* bounded malformed tail is idle */}
 if(W==0)return 0;long double low=100.L*V/W;return low<=60?low:min(100.L,60+logl(V/(0.6L*W)));
 });}
