#include <bits/stdc++.h>
using namespace std;
static bool feasibleCase(int N,const vector<long long>&A,const vector<long long>&B){
    if(N==2){
        if(A==B) return true;
        return B[0]==A[1]-1 && B[1]==A[0]+1;
    }
    long long sa=0,sb=0; for(auto v:A)sa+=v; for(auto v:B)sb+=v;
    return sa==sb;
}
int main(int argc,char**argv){
    if(argc<3){ printf("POINTS 0\n"); return 0; }
    ifstream in(argv[1]);
    int N;
    if(!(in>>N) || N<1){ printf("POINTS 0\n"); return 0; }
    vector<long long> A(N),B(N);
    for(int i=0;i<N;i++) if(!(in>>A[i])){ printf("POINTS 0\n"); return 0; }
    for(int i=0;i<N;i++) if(!(in>>B[i])){ printf("POINTS 0\n"); return 0; }
    bool feas = feasibleCase(N,A,B);
    ifstream out(argv[2]);
    string verdict;
    if(!(out>>verdict)){ printf("POINTS 0\n"); return 0; }
    if(verdict=="No"){
        string extra;
        if(out>>extra){ printf("POINTS 0\n"); return 0; }
        printf("POINTS %d\n", feas?0:100);
        return 0;
    }
    if(verdict!="Yes"){ printf("POINTS 0\n"); return 0; }
    long long m;
    if(!(out>>m) || m<0){ printf("POINTS 0\n"); return 0; }
    const long long MAXM = 5000000LL;
    if(m>MAXM){ printf("POINTS 0\n"); return 0; }
    vector<long long> cur=A;
    for(long long t=0;t<m;t++){
        long long i,j;
        if(!(out>>i>>j)){ printf("POINTS 0\n"); return 0; }
        if(i<1||i>N||j<1||j>N||i>=j){ printf("POINTS 0\n"); return 0; }
        long long a=cur[i-1], b=cur[j-1];
        cur[i-1]=b-1;
        cur[j-1]=a+1;
    }
    string extra;
    if(out>>extra){ printf("POINTS 0\n"); return 0; }
    bool ok=true;
    for(int i=0;i<N;i++) if(cur[i]!=B[i]){ ok=false; break; }
    if(!ok){ printf("POINTS 0\n"); return 0; }
    double m_std=0;
    if(argc>=4){
        ifstream rf(argv[3]);
        if(!(rf>>m_std)) m_std=1;
    } else m_std=1;
    if(m_std<0) m_std=1;
    double P;
    if(m_std<=0){
        P = (m==0?100.0:0.0);
    } else {
        double Plow = 60.0 * max(0.0, (2.0*m_std - (double)m)/m_std);
        if(Plow<=60.0){
            P=Plow;
        } else {
            double r=m_std/(double)m;
            P=60.0+log(r);
            if(P>100.0)P=100.0;
        }
    }
    if(P<0)P=0;
    if(P>100)P=100;
    printf("POINTS %.12f\n",P);
    return 0;
}
