#include "../common.hpp"
struct Sq{double x,y,c,s,rx,ry;};
GUARD int main(int argc,char**argv){
 if(argc!=4)return finish(0);ifstream in(argv[1]);int n;in>>n;Reader r(argv[2]);double L;if(!r.real(L)||L<=0)return finish(0);vector<Sq>a(n);const double eps=1e-7;
 for(int i=0;i<n;i++){double deg;if(!r.real(a[i].x)||!r.real(a[i].y)||!r.real(deg)||deg<0||deg>=180)return finish(0);double z=deg*acos(-1.0)/180;a[i].c=cos(z);a[i].s=sin(z);a[i].rx=.5*(abs(a[i].c)+abs(a[i].s));a[i].ry=a[i].rx;if(a[i].x-a[i].rx < -eps||a[i].y-a[i].ry< -eps||a[i].x+a[i].rx>L+eps||a[i].y+a[i].ry>L+eps)return finish(0);}if(!r.done())return finish(0);
 const double cell=sqrt(2.0);unordered_map<long long,vector<int>> grid;grid.reserve(n*2);auto key=[](int x,int y){return (long long)(uint32_t)x<<32^(uint32_t)y;};
 for(int i=0;i<n;i++){int gx=floor(a[i].x/cell),gy=floor(a[i].y/cell);for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++){auto it=grid.find(key(gx+dx,gy+dy));if(it==grid.end())continue;for(int j:it->second){double dx=a[i].x-a[j].x,dy=a[i].y-a[j].y;if(dx*dx+dy*dy>=2+4*eps)continue;bool separated=false;double axes[4][2]={{a[i].c,a[i].s},{-a[i].s,a[i].c},{a[j].c,a[j].s},{-a[j].s,a[j].c}};for(auto&ax:axes){double di=abs(ax[0]*a[i].c+ax[1]*a[i].s)+abs(ax[0]*(-a[i].s)+ax[1]*a[i].c);double dj=abs(ax[0]*a[j].c+ax[1]*a[j].s)+abs(ax[0]*(-a[j].s)+ax[1]*a[j].c);double dist=abs(dx*ax[0]+dy*ax[1]);if(dist>=(di+dj)/2-eps){separated=true;break;}}if(!separated)return finish(0);}}grid[key(gx,gy)].push_back(i);}
 double rt=sqrt((double)n);bool square=(long long)rt*(long long)rt==n;if(square)return finish(L<=rt+1e-12?100:0);ifstream ref(argv[3]);double s;ref>>s;if(!(s>0))return finish(0);return finish(minimize(L,s,60*s/L));
} ENDGUARD
