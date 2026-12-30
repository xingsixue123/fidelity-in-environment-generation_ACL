#include "common.hpp"
struct Square {double x,y;long double c,s;};
int main(int argc,char**argv){return checked(argc,[&](){
    ifstream in(argv[1]);int n;need(bool(in>>n));Reader out(argv[2]);
    double L=out.real();need(L>0);constexpr long double eps=1e-7L;
    vector<Square>a(n);const long double pi=acosl(-1.0L);
    for(auto &q:a){
        q.x=out.real();q.y=out.real();double angle=out.real();need(angle>=0&&angle<180);
        q.c=cosl(angle*pi/180);q.s=sinl(angle*pi/180);
        long double h=(fabsl(q.c)+fabsl(q.s))/2;
        need((long double)q.x>=h-eps&&(long double)L-q.x>=h-eps);
        need((long double)q.y>=h-eps&&(long double)L-q.y>=h-eps);
    }
    out.finish();sort(a.begin(),a.end(),[](auto&p,auto&q){return p.x<q.x;});
    multimap<double,int> active;vector<multimap<double,int>::iterator> where(n);
    int left=0;const long double reach=sqrtl(2.0L)+eps;
    for(int i=0;i<n;i++){
        while(left<i&&(long double)a[i].x-a[left].x>reach)active.erase(where[left++]);
        double lower=nextafter((double)((long double)a[i].y-reach),-INFINITY);
        long double upper=(long double)a[i].y+reach;
        for(auto it=active.lower_bound(lower);it!=active.end()&&(long double)it->first<=upper;++it){
            auto &p=a[i];auto &q=a[it->second];long double dx=(long double)p.x-q.x,dy=(long double)p.y-q.y;
            bool separate=false;
            for(auto axis:array<pair<long double,long double>,4>{{{p.c,p.s},{-p.s,p.c},{q.c,q.s},{-q.s,q.c}}}){
                auto [u,v]=axis;
                long double rp=(fabsl(u*p.c+v*p.s)+fabsl(-u*p.s+v*p.c))/2;
                long double rq=(fabsl(u*q.c+v*q.s)+fabsl(-u*q.s+v*q.c))/2;
                if(fabsl(dx*u+dy*v)>=rp+rq-eps){separate=true;break;}
            }
            need(separate);
        }
        where[i]=active.emplace(a[i].y,i);
    }
    int root=sqrt(n);if(root*root==n)return L<=root+1e-12?100.0:0.0;
    Reader ref(argv[3]);double s=ref.real();need(s>0);return min_score(L,s);
});}
