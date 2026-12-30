#include "common.h"
// Disjointness follows from max(value in left) < min(value in right).
// A set is an index interval iff cardinality == max_index-min_index+1.
struct Summary {int low,high,left,right,size;};
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a){
    Tokens in(a[1]),out(a[2]);int n=in.integer(1,4096),q=in.integer(1,65536),cnt=out.integer(n,2200000);
    vector<Summary> sets(cnt+1);
    for(int i=1;i<=n;i++){int v=in.integer(1,n);sets[i]={v,v,i,i,1};}
    for(int i=n+1;i<=cnt;i++){
        int u=out.integer(1,i-1),v=out.integer(1,i-1);auto A=sets[u],B=sets[v];require(A.high<B.low);
        sets[i]={A.low,B.high,min(A.left,B.left),max(A.right,B.right),A.size+B.size};
    }
    for(int i=0;i<q;i++){int l=in.integer(1,n),r=in.integer(l,n),k=out.integer(1,cnt);auto s=sets[k];require(s.left==l&&s.right==r&&s.size==r-l+1);}
    in.end();out.end();return minimizing(cnt,880000,100*(1-double(cnt)/2200000));
});}
