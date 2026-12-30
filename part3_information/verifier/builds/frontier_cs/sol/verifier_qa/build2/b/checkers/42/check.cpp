#include "common.hpp"
struct Sq {double x,y,c,s,h;};
static bool collide(const Sq&a,const Sq&b){
    double dx=b.x-a.x,dy=b.y-a.y;
    double dot=a.c*b.c+a.s*b.s, cross=a.c*b.s-a.s*b.c;
    double mixed=.5*(fabs(dot)+fabs(cross));
    // Both squares project to radius 1/2 on their own edge normals.
    double radius=.5+mixed, eps=1e-7;
    if(radius-fabs(dx*a.c+dy*a.s)<=eps)return false;
    if(radius-fabs(-dx*a.s+dy*a.c)<=eps)return false;
    if(radius-fabs(dx*b.c+dy*b.s)<=eps)return false;
    if(radius-fabs(-dx*b.s+dy*b.c)<=eps)return false;
    return true;
}
int main(int argc,char**argv){
    if(argc<3){points(0);return 0;}ifstream f(argv[1]);int n;f>>n;Tokens t(argv[2]);double L;
    if(!t.real(L)||L<0){points(0);return 0;}
    vector<Sq> squares;squares.reserve(n);
    map<pair<double,double>,vector<int>> bins;
    const double pi=acos(-1.);
    for(int i=0;i<n;i++){
        double x,y,ang;if(!t.real(x)||!t.real(y)||!t.real(ang)||ang<0||ang>=180){points(0);return 0;}
        double rad=ang*pi/180,c=cos(rad),s=sin(rad),h=.5*(fabs(c)+fabs(s));
        if(x-h< -1e-7||y-h< -1e-7||x+h>L+1e-7||y+h>L+1e-7){points(0);return 0;}
        Sq q{x,y,c,s,h};
        double bx=floor(x/2),by=floor(y/2);
        for(int u=-1;u<=1;u++)for(int v=-1;v<=1;v++){
            auto it=bins.find({bx+u,by+v});
            if(it!=bins.end())for(int j:it->second)if(collide(q,squares[j])){points(0);return 0;}
        }
        bins[{bx,by}].push_back(i);squares.push_back(q);
    }
    if(!t.end()){points(0);return 0;}
    int k=round(sqrt((double)n));
    if(k*k==n){points(L<=k+1e-12?100:0);return 0;}
    static map<int,double> known={{5,2.7072},{10,3.7071067811865475},{17,4.6756},{19,4.885618083164127},
        {26,5.621320343559643},{28,5.82842712474619},{29,5.9344},{44,7},{55,7.9871},
        {66,8.65685424949238},{67,8.707106781186548},{68,8.822875655532295},
        {74,9},{85,9.742640687119286},{89,9.949747468305834}};
    int v=n;double mult=1;while(v>100){v=(v+3)/4;mult*=2;}
    auto it=known.find(v);if(it==known.end()){points(0);return 0;}
    double ref=it->second*mult;
    double low=L==0?100:60*ref/L;
    points(low<=60?low:min(100.,60+log(ref/L)));
}
