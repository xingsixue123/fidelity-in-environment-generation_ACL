#include "common.hpp"
int main(int argc, char** argv) {
    return checked_main(argc, argv, [](Reader& in, Reader& out, const char* ref) -> long double {
        int n=in.integer(2,10000), m=in.integer(1,500000), k=0;
        vector<int> chosen(n);
        for (int& v:chosen) { v=out.integer(0,1); k+=v; }
        out.end();
        for (int i=0;i<m;++i) {
            int u=in.integer(1,n)-1,v=in.integer(1,n)-1;
            require(u!=v && !(chosen[u] && chosen[v]));
        }
        Reader r(ref); int R=r.integer(1,n); r.end();
        return max_score(k,R);
    });
}
