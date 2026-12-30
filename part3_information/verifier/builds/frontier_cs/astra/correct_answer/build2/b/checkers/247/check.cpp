#include "common.hpp"
int main(int argc,char **argv) {
    return checker(argc,argv,[](Reader& in,Reader& out,const char* ref)->ld {
        int n=in.integer(2,100); vector<i64>a(n),b(n);
        // The supplied official files contain entries up to 110 despite the
        // statement's bound of 100. These are trusted problem data, not output.
        for(auto &v:a) v=in.integer(INT_MIN,INT_MAX);
        for(auto &v:b) v=in.integer(INT_MIN,INT_MAX);
        in.finish();
        bool possible=accumulate(a.begin(),a.end(),0LL)==accumulate(b.begin(),b.end(),0LL);
        if(n==2) possible=(a==b || (a[1]-1==b[0] && a[0]+1==b[1]));
        string answer=out.token(); need(answer=="Yes" || answer=="No");
        if(answer=="No") { out.finish(); need(!possible); return 100; }
        need(possible);
        i64 m=out.integer(0);
        // At and above twice the reference, every sequence has score zero.
        // Early rejection avoids inventing a hard operation-count limit.
        if(!m) { out.finish(); need(a==b); return 100; }
        Reader r(ref); need(r.integer()==n && r.integer()==1);
        i64 standard=r.integer(0,LLONG_MAX/2); r.finish();
        if(!standard || m>=2*standard) return 0;
        for(i64 k=0;k<m;++k) {
            int i=out.integer(1,n)-1,j=out.integer(i+2,n)-1;
            i64 ai=a[i],aj=a[j];
            need(ai<LLONG_MAX && aj>LLONG_MIN);
            a[i]=aj-1; a[j]=ai+1;
        }
        out.finish(); need(a==b);
        return logarithmic(60*max((ld)0,((ld)2*standard-m)/standard),(ld)standard/m);
    });
}
