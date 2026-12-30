#include <bits/stdc++.h>
using namespace std;
static string slurp(const char*path,bool&trunc){
    trunc=false; FILE*f=fopen(path,"rb"); if(!f)return{}; const size_t CAP=96ull<<20; string s; s.reserve(1<<20); char b[1<<16]; size_t tot=0;
    while(tot<CAP){ size_t w=min(sizeof(b),CAP-tot); size_t n=fread(b,1,w,f); if(!n)break; s.append(b,n); tot+=n; }
    if(tot==CAP){char c; if(fread(&c,1,1,f)==1)trunc=true;} fclose(f); return s;
}
struct Tok{const string&s;size_t i=0;Tok(const string&x):s(x){} bool next(string&o){while(i<s.size()&&isspace((unsigned char)s[i]))++i; if(i>=s.size())return false; size_t j=i; while(j<s.size()&&!isspace((unsigned char)s[j]))++j; o.assign(s,i,j-i); i=j; return true;}};
static bool pi(const string&t,long long&v){if(t.empty())return false; errno=0; char*e=nullptr; long long x=strtoll(t.c_str(),&e,10); if(errno||e!=t.c_str()+t.size())return false; v=x; return true;}
static string lower(string s){ for(char&c:s)c=(char)tolower((unsigned char)c); return s; }
int main(int argc,char**argv){
    if(argc<3){printf("POINTS 0\n");return 0;}
    ifstream in(argv[1]); long long N;
    if(!(in>>N)||N<1){printf("POINTS 0\n");return 0;}
    vector<long long> A((size_t)N),B((size_t)N);
    long long sumA=0,sumB=0;
    for(long long i=0;i<N;i++){ if(!(in>>A[i])){printf("POINTS 0\n");return 0;} sumA+=A[i]; }
    for(long long i=0;i<N;i++){ if(!(in>>B[i])){printf("POINTS 0\n");return 0;} sumB+=B[i]; }
    bool possible;
    if(N==1) possible=(A[0]==B[0]);
    else if(N==2) possible=(A[0]==B[0]&&A[1]==B[1]) || (B[0]==A[1]-1 && B[1]==A[0]+1);
    else possible=(sumA==sumB);

    bool trunc=false; string data=slurp(argv[2],trunc); if(trunc){printf("POINTS 0\n");return 0;}
    Tok tk(data); string t;
    if(!tk.next(t)){printf("POINTS 0\n");return 0;}
    string verdict=lower(t);
    if(!possible){
        // Correct No gets full marks; anything else is invalid.
        if(verdict=="no" && !tk.next(t)){ printf("POINTS 100.000000000000\n"); return 0; }
        printf("POINTS 0\n"); return 0;
    }
    if(verdict!="yes"){ printf("POINTS 0\n"); return 0; }
    long long M;
    if(!tk.next(t)||!pi(t,M)||M<0||M>10000000LL){printf("POINTS 0\n");return 0;}
    vector<long long> cur=A;
    for(long long q=0;q<M;q++){
        long long i,j;
        if(!tk.next(t)||!pi(t,i)){printf("POINTS 0\n");return 0;}
        if(!tk.next(t)||!pi(t,j)){printf("POINTS 0\n");return 0;}
        if(i<1||j>N||i>=j){printf("POINTS 0\n");return 0;}
        long long ai=cur[(size_t)i-1], aj=cur[(size_t)j-1];
        cur[(size_t)i-1]=aj-1;
        cur[(size_t)j-1]=ai+1;
    }
    if(tk.next(t)){printf("POINTS 0\n");return 0;}
    for(long long i=0;i<N;i++) if(cur[(size_t)i]!=B[(size_t)i]){printf("POINTS 0\n");return 0;}

    long long H=0;
    if(argc>=4){FILE*rf=fopen(argv[3],"rb"); if(rf){ if(fscanf(rf,"%lld",&H)!=1)H=0; fclose(rf);} }
    long double P;
    if(M==0) P=100.0L;
    else if(H<=0) P=0.0L;
    else {
        long double low=60.0L*max((long double)0.0,(2.0L*(long double)H-(long double)M)/(long double)H);
        if(low<=60.0L) P=max((long double)0.0,low);
        else {
            long double r=(long double)H/(long double)M;
            P=min((long double)100.0,60.0L+logl(r));
        }
    }
    P=min((long double)100.0,max((long double)0.0,P));
    printf("POINTS %.12Lf\n",P);
    return 0;
}
