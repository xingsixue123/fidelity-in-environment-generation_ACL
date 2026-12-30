#include "common.h"
int main(int argc, char **argv) {
    return run_checker(argc, argv, [](char **a) -> long double {
        Reader in(a[1]),out(a[2]); int n=in.integer(2,100);
        vector<long long>A(n),B(n);
        // Actual supplied inputs include entries above the printed upper bound 100.
        for(auto &x:A)x=in.integer(-1000000000,1000000000);
        for(auto &x:B)x=in.integer(-1000000000,1000000000);
        bool possible=accumulate(A.begin(),A.end(),0LL)==accumulate(B.begin(),B.end(),0LL);
        if(n==2) possible=A==B || (B[0]==A[1]-1 && B[1]==A[0]+1);
        string answer=out.token();require(answer=="Yes" || answer=="No");
        if(answer=="No") {out.end();return possible ? 0 : 100;}
        require(possible);
        long long m=out.integer(0,LLONG_MAX);
        if(m==0) {out.end();return A==B ? 100 : 0;}
        Reader ref(a[3]);long long standard=ref.integer(0,1000000000);
        // These counts can only score zero, independently of their feasibility.
        if(standard==0 || m>=2*standard) return 0;
        for(long long k=0;k<m;++k) {
            int i=out.integer(1,n)-1,j=out.integer(i+2,n)-1;
            long long u=A[i],v=A[j];A[i]=v-1;A[j]=u+1;
        }
        out.end();require(A==B);
        if(m>=standard) return 60.L*(2*standard-m)/standard;
        return min(100.L,60+logl((long double)standard/m));
    });
}
