#include "../common.hpp"
GUARD int main(int argc,char**argv){
 if(argc!=4)return finish(0);ifstream in(argv[1]);int n;in>>n;vector<long long>a(n),b(n);for(auto&x:a)in>>x;for(auto&x:b)in>>x;ifstream ref(argv[3]);int feasible;long long stdm;ref>>feasible>>stdm;Reader r(argv[2]);if(!r.next())return finish(0);string ans=r.tok;if(!feasible)return finish(ans=="No"&&r.done()?100:0);if(ans!="Yes")return finish(0);long long m;if(!r.integer(m)||m<0)return finish(0);if((stdm==0&&m>0)||(stdm>0&&m>2*stdm))return finish(0);
 for(long long k=0;k<m;k++){long long i,j;if(!r.integer(i)||!r.integer(j)||i<1||i>=j||j>n)return finish(0);--i;--j;long long x=a[i],y=a[j];a[i]=y-1;a[j]=x+1;}if(!r.done()||a!=b)return finish(0);if(m==0)return finish(100);if(stdm==0)return finish(0);return finish(minimize(m,stdm,60*max(0.0,(2.0*stdm-m)/stdm)));
} ENDGUARD
