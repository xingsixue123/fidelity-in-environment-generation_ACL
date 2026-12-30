#include "common.h"
int main(int argc, char **argv) {
    return run_checker(argc, argv, [](char **a) -> long double {
        Reader in(a[1]),out(a[2]); int n=in.integer(2,10000),m=in.integer(1,500000);
        vector<unsigned char> selected(n); int K=0;
        for(auto &x:selected) {x=out.integer(0,1);K+=x;} out.end();
        for(int i=0;i<m;++i) {
            int u=in.integer(1,n)-1,v=in.integer(1,n)-1;
            require(!(selected[u] && selected[v]));
        }
        Reader ref(a[3]); int R=ref.integer(1,n);
        return max_score(K,R);
    });
}
