#include "../common.hpp"
int main(int argc,char**argv){
    if(argc!=4){points(0);return 0;} ifstream in(argv[1]),ref(argv[3]); int n,R;
    if(!(in>>n) || !(ref>>R) || R<=0){points(0);return 0;}
    Reader out(argv[2]); long long mm;
    if(!out.integer(mm) || mm<0 || mm>n || mm>6000){points(0);return 0;}
    int m=mm, need=(int)sqrt(n/2.0);
    if(m<need){points(0);return 0;}
    int lim=1;while(lim<=n)lim*=2;
    vector<unsigned char> seen(lim),used(n+1);
    vector<int> a; a.reserve(m);
    for(int i=0;i<m;i++){long long v;if(!out.integer(v)||v<1||v>n||used[v]){points(0);return 0;}used[v]=1;a.push_back(v);}
    if(!out.done()){points(0);return 0;}
    for(int i=0;i<m;i++)for(int j=0;j<i;j++){int x=a[i]^a[j];if(seen[x]){points(0);return 0;}seen[x]=1;}
    points(maxscore(m,R,60.0*m/R));
}
