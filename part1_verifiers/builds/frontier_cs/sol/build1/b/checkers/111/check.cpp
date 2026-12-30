#include "../common.h"
int main(int argc,char**argv){
 if(argc!=4)reject();ifstream in(argv[1]);int n;if(!(in>>n)||n<1||n>10000000)reject();
 Scan o(argv[2]);long long m=o.integer();int req=floor(sqrt(n/2.0));
 if(m<req||m>n)reject();int bits=0;while((1<<bits)<=n)bits++;
 if(m*(m-1)/2>=(1LL<<bits))reject();
 vector<int> a; a.reserve(m);vector<unsigned char> used(n+1);
 for(int i=0;i<m;i++){long long x=o.integer();if(x<1||x>n||used[x])reject();used[x]=1;a.push_back(x);}
 o.finish();vector<unsigned char> seen(1<<bits);
 for(int i=0;i<m;i++)for(int j=0;j<i;j++){
  int z=a[i]^a[j];if(seen[z])reject();seen[z]=1;
 }
 double R=refreal(argv[3]);if(R<=0)reject();double low=60*m/R;
 award(low<=60?low:min(100.0,60+log(m/R)));
}
