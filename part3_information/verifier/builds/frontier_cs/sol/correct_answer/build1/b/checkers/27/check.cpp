#include "../common.hpp"
int main(int argc, char** argv) { try {
    if(argc!=4) return report(0);
    Scan in(argv[1]), out(argv[2], 4'000'000); int n=in.integer(),m=in.integer();
    int k=out.integer(); if(k<0||k>n*m) return report(0);
    bool tr=n>m; int rows=tr?m:n;
    vector<vector<int>> v(rows);
    unordered_set<long long> seen; seen.reserve(k*2+1);
    for(int i=0;i<k;i++) { int r=out.integer(),c=out.integer();
        if(r<1||r>n||c<1||c>m||!seen.insert(1LL*(r-1)*m+c-1).second) return report(0);
        v[tr?c-1:r-1].push_back(tr?r-1:c-1);
    }
    out.end();
    for(auto &a:v) sort(a.begin(),a.end());
    for(int i=0;i<rows;i++) for(int j=i+1;j<rows;j++) {
        int p=0,q=0,hits=0; auto &a=v[i],&b=v[j];
        while(p<(int)a.size() && q<(int)b.size()) {
            if(a[p]==b[q]) { if(++hits==2) return report(0); ++p;++q; }
            else if(a[p]<b[q]) ++p; else ++q;
        }
    }
    double U=floor(min({n*sqrt((double)m)+m,m*sqrt((double)n)+n,(double)n*m}));
    double low=100*min(1.0,max(0.0,k/(1.5*U)));
    return report(maxScore(k,0.9*U,low));
} catch(...) {return report(0);} }
