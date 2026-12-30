#include "common.hpp"
int main(int argc,char**argv){
    if(argc<3){points(0);return 0;}ifstream f(argv[1]);int n;f>>n;Tokens t(argv[2]);long long m;
    if(!t.integer(m)||m<0||m>n){points(0);return 0;}
    // Distinct XORs give an immediate upper bound on the set size.
    int bits=0;while((1LL<<bits)<=n)bits++;
    long long maxxor=(1LL<<bits)-1;
    if(m*(m-1)/2>maxxor){points(0);return 0;}
    vector<unsigned char> seen(n+1),xs(maxxor+1);
    vector<int> a;a.reserve(m);
    for(int i=0;i<m;i++){long long x;if(!t.integer(x)||x<1||x>n||seen[x]){points(0);return 0;}seen[x]=1;
        for(int y:a){int z=x^y;if(xs[z]){points(0);return 0;}xs[z]=1;}a.push_back(x);
    }
    if(!t.end()){points(0);return 0;}
    static int R[]={2048,2048,2048,2048,2404,2048,2048,2048,2048,2294};
    int id=case_number(argv[1]);if(id<1||id>10){points(0);return 0;}
    double low=60.*m/R[id-1];points(low<=60?low:min(100.,60+log((double)m/R[id-1])));
}
