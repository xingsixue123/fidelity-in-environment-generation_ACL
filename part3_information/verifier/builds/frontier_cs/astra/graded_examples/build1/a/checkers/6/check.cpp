#include "common.hpp"
double check(int argc,char **argv){
    require(argc==4);Reader in(argv[1]),out(argv[2]);int t=in.integer(1,100000);double total=0;
    for(int z=0;z<t;z++){
        int n=in.integer(1,40),m=in.integer(0,n*(n-1)/2);bool want[41][41]={},got[41][41]={},seen[41]={};
        for(int i=0;i<m;i++){int a=in.integer(1,n),b=in.integer(1,n);want[a][b]=want[b][a]=true;}
        int k=out.integer(1,240);for(int i=0;i<k;i++)require(out.integer(1,240)==k);
        vector<int> prev(k),row(k);
        for(int i=0;i<k;i++)for(int j=0;j<k;j++){
            int c=out.integer(1,n);seen[c]=true;row[j]=c;
            if(j&&row[j-1]!=c){int b=row[j-1];require(want[c][b]);got[c][b]=got[b][c]=true;}
            if(i&&prev[j]!=c){int b=prev[j];require(want[c][b]);got[c][b]=got[b][c]=true;}
            prev[j]=c;
        }
        for(int a=1;a<=n;a++){require(seen[a]);for(int b=a+1;b<=n;b++)require(want[a][b]==got[a][b]);}
        total+=minimizing(k,1.5*n,60*max(0.0,(6.0-double(k)/n)/4.5));
    }
    out.end();return total/t;
}
int main(int argc,char **argv){try{points(check(argc,argv));}catch(...){points(0);}}
