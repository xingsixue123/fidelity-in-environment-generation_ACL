#include <bits/stdc++.h>
using namespace std;
struct R{FILE*f;R(const char*p){f=fopen(p,"rb");}~R(){if(f)fclose(f);}bool tok(string&s){s.clear();if(!f)return 0;int c;do{c=fgetc(f);if(c==EOF)return 0;}while(isspace(c));do{if(s.size()>100000)return 0;s+=char(c);c=fgetc(f);}while(c!=EOF&&!isspace(c));return 1;}bool num(long long&x){string s;if(!tok(s))return 0;auto z=from_chars(s.data(),s.data()+s.size(),x);return z.ec==errc()&&z.ptr==s.data()+s.size();}};
int main(int argc,char**argv){
    if(argc<3){cout<<"POINTS 0\n";return 0;}ifstream in(argv[1]);int n;in>>n;vector<int>a(n);for(int&x:a)in>>x;R out(argv[2]);long long x,m;
    if(!out.num(x)||!out.num(m)||x<1||x>n||m<0||m>230LL*n){cout<<"POINTS 0\n";return 0;}
    for(long long i=0;i<m;i++){
        long long l,r,d;if(!out.num(l)||!out.num(r)||!out.num(d)||l<1||r>n||r-l+1!=x||(d!=0&&d!=1)){cout<<"POINTS 0\n";return 0;}
        if(d==0)rotate(a.begin()+l-1,a.begin()+l,a.begin()+r);else rotate(a.begin()+l-1,a.begin()+r-1,a.begin()+r);
    }
    string e;if(out.tok(e)){cout<<"POINTS 0\n";return 0;}for(int i=0;i<n;i++)if(a[i]!=i+1){cout<<"POINTS 0\n";return 0;}
    if(m==0){cout<<"POINTS 100\n";return 0;}double low=60*max(0.0,(230.0*n-m)/(207.0*n));double pts=low<=60?low:min(100.0,60+log(23.0*n/m));cout<<setprecision(12)<<"POINTS "<<pts<<"\n";
}
