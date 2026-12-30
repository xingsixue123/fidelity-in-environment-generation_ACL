#include "../common.h"
int main(int argc,char**argv){
 if(argc<4){points(0);return 0;}ifstream in(argv[1]),ref(argv[3]);int n,m;if(!(in>>n)||n<1||n>200000){points(0);return 0;}
 vector<int>a(n);for(int &x:a)in>>x;in>>m;if(m<0||m>600000){points(0);return 0;}
 vector<pair<int,int>> j(m);for(auto &[x,y]:j)in>>x>>y;
 long double B,H;if(!(ref>>B>>H)||H<0||B<=H){points(0);return 0;}
 Tokens o(argv[2]);long long rounds;if(!o.integer(rounds)||rounds<0||rounds>m){points(0);return 0;}
 unsigned long long dist=0;
 for(int k=0;k<rounds;k++){
  swap(a[j[k].first],a[j[k].second]);long long u,v;
  if(!o.integer(u)||!o.integer(v)||u<0||u>=n||v<0||v>=n){points(0);return 0;}
  swap(a[u],a[v]);dist+=llabs(u-v);
 }
 long long reported; if(!o.integer(reported)||reported<0||!o.end()){points(0);return 0;}
 unsigned long long V=(unsigned long long)rounds*dist;
 if((unsigned long long)reported!=V){points(0);return 0;}
 for(int i=0;i<n;i++)if(a[i]!=i){points(0);return 0;}
 long double low=60*max((long double)0,(B-V)/(B-H));
 points(minscore(V,(double)H,(double)low));
}
