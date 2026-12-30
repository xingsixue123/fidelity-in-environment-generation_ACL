#include "common.hpp"
struct Node{uint16_t lo,hi,left,right,size;};
double check(int argc,char **argv){
    require(argc==4);Reader in(argv[1]),out(argv[2]);int n=in.integer(1,4096),q=in.integer(1,65536);vector<int>a(n+1);for(int i=1;i<=n;i++)a[i]=in.integer(1,n);
    vector<pair<int,int>>queries(q);for(auto &[l,r]:queries){l=in.integer(1,n);r=in.integer(l,n);}
    int cnt=out.integer(n,2200000);vector<Node>s(cnt+1);
    for(int i=1;i<=n;i++)s[i]={(uint16_t)a[i],(uint16_t)a[i],(uint16_t)i,(uint16_t)i,1};
    for(int i=n+1;i<=cnt;i++){
        int u=out.integer(1,i-1),v=out.integer(1,i-1);auto &A=s[u];auto &B=s[v];require(A.hi<B.lo);
        s[i]={A.lo,B.hi,min(A.left,B.left),max(A.right,B.right),(uint16_t)(A.size+B.size)};
    }
    for(auto [l,r]:queries){int k=out.integer(1,cnt);auto &S=s[k];require(S.left==l&&S.right==r&&S.size==r-l+1);}
    out.end();return minimizing(cnt,880000,100*(1-cnt/2200000.0));
}
int main(int argc,char **argv){try{points(check(argc,argv));}catch(...){points(0);}}
