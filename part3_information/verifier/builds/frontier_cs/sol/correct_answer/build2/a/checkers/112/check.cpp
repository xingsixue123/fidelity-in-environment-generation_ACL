#include "../common.hpp"
int main(int argc,char**argv){try{if(argc!=4)throw 1;Reader in(argv[1],1000),out(argv[2],100000),ref(argv[3],1000);int n;if(!in.num(n)||n<2||n>1000)throw 1;string t;if(!ref.token(t))throw 1;double R=stod(t);if(!isfinite(R)||R<=0)throw 1;
 auto real=[&](double &x){string s;if(!out.token(s))return false;try{size_t pos=0;x=stod(s,&pos);return pos==s.size()&&isfinite(x);}catch(...){return false;}};
 double claimed;if(!real(claimed)||claimed<0)throw 1;vector<array<double,3>> a(n);for(auto &p:a){double norm=0;for(double &v:p){if(!real(v))throw 1;norm+=v*v;}if(!isfinite(norm)||norm>1+2e-9)throw 1;}
 if(!out.end())throw 1;double best=10;for(int i=0;i<n;i++)for(int j=0;j<i;j++){double ds=0;for(int k=0;k<3;k++){double q=a[i][k]-a[j][k];ds+=q*q;}best=min(best,sqrt(ds));}
 if(abs(claimed-best)>1e-6*max({1.0,abs(claimed),abs(best)}))throw 1;
 double low=60*best/R;points(low<=60?low:min(100.0,60+log(best/R)));
 }catch(...){points(0);}}
