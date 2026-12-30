#include "../common.h"
struct Sq{double x,y,c,s,h;};
static bool collide(const Sq&a,const Sq&b){
 double dx=b.x-a.x,dy=b.y-a.y;
 auto gap=[&](double ux,double uy){
  double ea=0.5*(abs(ux*a.c+uy*a.s)+abs(-ux*a.s+uy*a.c));
  double eb=0.5*(abs(ux*b.c+uy*b.s)+abs(-ux*b.s+uy*b.c));
  return abs(dx*ux+dy*uy)-ea-eb;
 };
 double separation=max({gap(a.c,a.s),gap(-a.s,a.c),gap(b.c,b.s),gap(-b.s,b.c)});
 return separation< -1e-7;
}
int main(int argc,char**argv){
 if(argc!=4)reject();ifstream in(argv[1]);int n;if(!(in>>n)||n<1||n>100000)reject();
 Scan o(argv[2]);double L=o.real();if(L<=0)reject();
 vector<Sq> squares; squares.reserve(n);
 constexpr double pi=3.1415926535897932384626433832795;
 for(int i=0;i<n;i++){
  double x=o.real(),y=o.real(),angle=o.real();if(angle<0||angle>=180)reject();
  double rad=angle*pi/180,c=cos(rad),s=sin(rad),h=0.5*(abs(c)+abs(s));
  if(x-h< -1e-7||y-h< -1e-7||x+h>L+1e-7||y+h>L+1e-7)reject();
  squares.push_back({x,y,c,s,h});
 }
 o.finish();
 vector<int> order(n);iota(order.begin(),order.end(),0);
 sort(order.begin(),order.end(),[&](int i,int j){return squares[i].x<squares[j].x;});
 set<pair<double,int>> active;int head=0;
 constexpr double reach=1.414214;
 for(int tail=0;tail<n;tail++){
  int i=order[tail];const auto &a=squares[i];
  while(head<tail && a.x-squares[order[head]].x>reach){
   int j=order[head++];active.erase({squares[j].y,j});
  }
  auto it=active.lower_bound({a.y-reach,numeric_limits<int>::min()});
  while(it!=active.end() && it->first<=a.y+reach){
   if(collide(a,squares[it->second]))reject();++it;
  }
  active.insert({a.y,i});
 }
 int root=sqrt(n);if(root*root==n){award(L<=root+1e-12?100:0);return 0;}
 double ref=refreal(argv[3]);if(ref<=0)reject();double low=60*ref/L;
 award(low<=60?low:min(100.0,60+log(ref/L)));
}
