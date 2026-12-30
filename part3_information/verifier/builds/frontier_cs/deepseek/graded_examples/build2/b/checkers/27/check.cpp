#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    ios::sync_with_stdio(false); cin.tie(nullptr);
    if(argc<3){cout<<"POINTS 0\n";return 0;}
    ifstream fin(argv[1]);
    long long n,m; if(!(fin>>n>>m) || n<1 || m<1){cout<<"POINTS 0\n";return 0;}
    ifstream fout(argv[2]);
    long long k; if(!(fout>>k) || k<0){cout<<"POINTS 0\n";return 0;}
    if(k > n*m){cout<<"POINTS 0\n";return 0;}
    vector<int> R(k),C(k);
    unordered_set<long long> seen; seen.reserve((size_t)k*2+10);
    for(long long i=0;i<k;i++){
        long long r,c; if(!(fout>>r>>c) || r<1||r>n||c<1||c>m){cout<<"POINTS 0\n";return 0;}
        long long code=(r-1)*m+(c-1);
        if(!seen.insert(code).second){cout<<"POINTS 0\n";return 0;}
        R[i]=(int)(r-1); C[i]=(int)(c-1);
    }
    string extra; if(fout>>extra){cout<<"POINTS 0\n";return 0;}
    // Rectangle detection.  Group along the smaller dimension.
    bool bad=false;
    if(n <= m){
        vector<vector<int>> rows(n);
        for(long long i=0;i<k;i++) rows[R[i]].push_back(C[i]);
        for(auto &v: rows) sort(v.begin(), v.end());
        vector<int> rowsWith;
        for(long long r=0;r<n;r++) if(rows[r].size()>=2) rowsWith.push_back((int)r);
        for(size_t a=0;a<rowsWith.size() && !bad;a++){
            const auto &A=rows[rowsWith[a]];
            for(size_t b=a+1;b<rowsWith.size() && !bad;b++){
                const auto &B=rows[rowsWith[b]];
                size_t i=0,j=0; int common=0;
                while(i<A.size() && j<B.size()){
                    if(A[i]==B[j]){ common++; if(common>=2){bad=true;break;} i++;j++; }
                    else if(A[i]<B[j]) i++;
                    else j++;
                }
            }
        }
    } else {
        vector<vector<int>> cols(m);
        for(long long i=0;i<k;i++) cols[C[i]].push_back(R[i]);
        for(auto &v: cols) sort(v.begin(), v.end());
        vector<int> colsWith;
        for(long long c=0;c<m;c++) if(cols[c].size()>=2) colsWith.push_back((int)c);
        for(size_t a=0;a<colsWith.size() && !bad;a++){
            const auto &A=cols[colsWith[a]];
            for(size_t b=a+1;b<colsWith.size() && !bad;b++){
                const auto &B=cols[colsWith[b]];
                size_t i=0,j=0; int common=0;
                while(i<A.size() && j<B.size()){
                    if(A[i]==B[j]){ common++; if(common>=2){bad=true;break;} i++;j++; }
                    else if(A[i]<B[j]) i++;
                    else j++;
                }
            }
        }
    }
    if(bad){cout<<"POINTS 0\n";return 0;}
    long double U=floorl(min(min((long double)n*sqrtl((long double)m)+(long double)m,
                                  (long double)m*sqrtl((long double)n)+(long double)n),
                                  (long double)n*(long double)m));
    long double a=0.9L*U;
    long double x=(long double)k;
    long double L=100.0L*min((long double)1.0L,max((long double)0.0L, x/(1.5L*U)));
    long double P;
    if(L<=60.0L) P=L;
    else {
        if(!(a>0.0L)) P=100;
        else P=min((long double)100.0L,60.0L+logl(x/a));
    }
    if(!isfinite((double)P)) P=0;
    P=max((long double)0.0L,min((long double)100.0L,P));
    cout<<setprecision(12)<<"POINTS "<<(double)P<<"\n";
    return 0;
}
