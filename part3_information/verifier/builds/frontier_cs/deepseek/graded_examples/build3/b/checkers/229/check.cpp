#include <bits/stdc++.h>
using namespace std;
static int lisLen(const vector<long long>& a){
    vector<long long> tails; tails.reserve(a.size());
    for(long long v:a){
        auto it=lower_bound(tails.begin(),tails.end(),v);
        if(it==tails.end()) tails.push_back(v);
        else *it=v;
    }
    return (int)tails.size();
}
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    ios::sync_with_stdio(false); cin.tie(nullptr);
    ifstream fin(argv[1]); long long n,x; if(!(fin>>n>>x) || n<1){printf("POINTS 0\n");return 0;}
    vector<long long> t(n);
    for(long long i=0;i<n;i++) if(!(fin>>t[i])){printf("POINTS 0\n");return 0;}
    ifstream fo(argv[2]);
    long long claim; if(!(fo>>claim)){printf("POINTS 0\n");return 0;}
    vector<long long> diff(n+1,0);
    for(int k=0;k<10;k++){
        long long l,r,d; if(!(fo>>l>>r>>d)){printf("POINTS 0\n");return 0;}
        if(l<1||r>n||l>r||d< -x||d>x){printf("POINTS 0\n");return 0;}
        diff[l-1]+=d; diff[r]-=d;
    }
    string extra; if(fo>>extra){printf("POINTS 0\n");return 0;}
    long long cur=0;
    for(long long i=0;i<n;i++){ cur+=diff[i]; t[i]+=cur; }
    int len=lisLen(t);
    double Plow=100.0*(double)len/(double)n;
    double P;
    if(Plow<=60.0) P=Plow;
    else { double a=0.6*(double)n; P=min(100.0,60.0+log((double)len/a)); }
    if(P<0)P=0; if(P>100)P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
