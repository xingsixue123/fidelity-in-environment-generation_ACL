#include <bits/stdc++.h>
using namespace std;
static bool feasible(const vector<long long>& A,const vector<long long>& B){
    int n=A.size();
    long long sa=0,sb=0; for(auto v:A)sa+=v; for(auto v:B)sb+=v;
    if(sa!=sb) return false;
    if(n==2){
        long long da=A[0]-A[1]+1, db=B[0]-B[1]+1;
        return da*da==db*db;
    }
    return true;
}
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    ios::sync_with_stdio(false); cin.tie(nullptr);
    ifstream fin(argv[1]); int n; if(!(fin>>n)){printf("POINTS 0\n");return 0;}
    vector<long long> A(n),B(n);
    for(int i=0;i<n;i++) if(!(fin>>A[i])){printf("POINTS 0\n");return 0;}
    for(int i=0;i<n;i++) if(!(fin>>B[i])){printf("POINTS 0\n");return 0;}
    bool feas=feasible(A,B);
    ifstream fo(argv[2]); string first;
    if(!(fo>>first)){printf("POINTS 0\n");return 0;}
    if(first=="No"){
        string extra; if(fo>>extra){printf("POINTS 0\n");return 0;}
        printf("POINTS %.10f\n", feas?0.0:100.0);
        return 0;
    }
    if(first!="Yes"){printf("POINTS 0\n");return 0;}
    long long m; if(!(fo>>m) || m<0 || m>5000000){printf("POINTS 0\n");return 0;}
    vector<long long> C=A;
    bool ok=true;
    for(long long k=0;k<m;k++){
        long long i,j; if(!(fo>>i>>j)){ok=false;break;}
        if(i<1||j<1||i>n||j>n||i>=j){ok=false;break;}
        long long ai=C[i-1], aj=C[j-1];
        C[i-1]=aj-1; C[j-1]=ai+1;
    }
    string extra; if(ok && (fo>>extra)) ok=false;
    if(!ok || C!=B){printf("POINTS 0\n");return 0;}
    if(!feas){printf("POINTS 0\n");return 0;}
    long long mstd=0; { ifstream rf(argv[3]); long long v; if(rf>>v) mstd=v; }
    double P;
    if(mstd==0){
        P=(m==0?100.0:0.0);
    } else {
        double Plow=60.0*max(0.0,((double)(2*mstd)-(double)m)/(double)mstd);
        if(Plow<=60.0) P=max(0.0,Plow);
        else P=min(100.0,60.0+log((double)mstd/(double)m));
    }
    if(P<0)P=0; if(P>100)P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
