#include "../common.hpp"
GUARD int main(int argc,char**argv){
 if(argc!=4)return finish(0);ifstream in(argv[1]);int n;in>>n;Reader r(argv[2]);long long m,need=sqrt((double)n/2);while(need*need<n/2)need++;while((need-1)*(need-1)>=n/2&&need>0)need--;need=floor(sqrt((double)n/2.0));if(!r.integer(m)||m<need||m>n||m*(m-1)/2>(1LL<<24))return finish(0);
 vector<int>a(m);vector<char> used(n+1),seen(1<<24);for(int&i:a){long long x;if(!r.integer(x)||x<1||x>n||used[x])return finish(0);i=x;used[x]=1;}if(!r.done())return finish(0);
 for(int i=0;i<m;i++)for(int j=0;j<i;j++){int x=a[i]^a[j];if(seen[x])return finish(0);seen[x]=1;}ifstream ref(argv[3]);double R;ref>>R;if(!(R>0))return finish(0);return finish(maximize(m,R,60.0*m/R));
} ENDGUARD
