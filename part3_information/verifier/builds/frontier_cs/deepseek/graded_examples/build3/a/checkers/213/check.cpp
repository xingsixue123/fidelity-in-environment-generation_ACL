#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    ifstream fin(argv[1]); if(!fin){printf("POINTS 0\n");return 0;}
    int n; if(!(fin>>n)){printf("POINTS 0\n");return 0;}
    vector<int> a(n);
    for(int i=0;i<n;i++) if(!(fin>>a[i])){printf("POINTS 0\n");return 0;}
    ifstream fout(argv[2]); if(!fout){printf("POINTS 0\n");return 0;}
    long long x,m; if(!(fout>>x>>m)){printf("POINTS 0\n");return 0;}
    if(x<1||x>n){printf("POINTS 0\n");return 0;}
    if(m<0||m>230LL*n){printf("POINTS 0\n");return 0;}
    vector<int> b=a;
    for(long long it=0;it<m;it++){
        long long l,r,d; if(!(fout>>l>>r>>d)){printf("POINTS 0\n");return 0;}
        if(l<1||r>n||l>r||r-l+1!=x||(d!=0&&d!=1)){printf("POINTS 0\n");return 0;}
        size_t L=(size_t)(l-1), R=(size_t)(r-1);
        if(d==0){ // left shift by 1
            int first=b[L];
            for(size_t i=L;i<R;i++) b[i]=b[i+1];
            b[R]=first;
        } else { // right shift by 1
            int last=b[R];
            for(size_t i=R;i>L;i--) b[i]=b[i-1];
            b[L]=last;
        }
    }
    for(int i=0;i<n;i++) if(b[i]!=i+1){printf("POINTS 0\n");return 0;}
    if(m==0){printf("POINTS 100\n");return 0;}
    double N=(double)n;
    double Plow=60.0*max(0.0,((double)(230LL*n-m))/(207.0*N));
    double P;
    if(Plow<=60.0) P=max(0.0,Plow);
    else { double r=(23.0*N)/(double)m; P=min(100.0,60.0+log(r)); }
    if(!isfinite(P))P=0;
    P=max(0.0,min(100.0,P));
    printf("POINTS %.10f\n",P);
    return 0;
}
