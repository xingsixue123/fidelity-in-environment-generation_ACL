#include "../common.hpp"
int main(int argc,char**argv){
    if(argc<4||tooLarge(argv[2],32'000'000)){answer(0);return 0;}Scan in(argv[1]),out(argv[2]);long long z;
    if(!in.integer(z)){answer(0);return 0;}int n=z;vector<int> a(n);
    for(int& v:a){if(!in.integer(z)){answer(0);return 0;}v=z;}
    long long x,m;if(!out.integer(x)||!out.integer(m)||x<1||x>n||m<0||m>230LL*n){answer(0);return 0;}
    for(int i=0;i<m;i++){
        long long l,r,d;if(!out.integer(l)||!out.integer(r)||!out.integer(d)||l<1||r>n||r-l+1!=x||(d!=0&&d!=1)){answer(0);return 0;}
        --l;--r;
        if(d==0)rotate(a.begin()+l,a.begin()+l+1,a.begin()+r+1);
        else rotate(a.begin()+l,a.begin()+r,a.begin()+r+1);
    }
    if(!out.end()){answer(0);return 0;}
    for(int i=0;i<n;i++)if(a[i]!=i+1){answer(0);return 0;}
    double low=60*max(0.0,(230.0*n-m)/(207.0*n));answer(minscore(m,23.0*n,low));
}
