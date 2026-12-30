#include <bits/stdc++.h>
using namespace std;
struct R{
    FILE*f;R(const char*p){f=fopen(p,"rb");}~R(){if(f)fclose(f);}
    bool tok(string&s){s.clear();if(!f)return 0;int c;do{c=fgetc(f);if(c==EOF)return 0;}while(isspace(c));do{if(s.size()>100000)return 0;s+=char(c);c=fgetc(f);}while(c!=EOF&&!isspace(c));return 1;}
    bool num(long long&x){string s;if(!tok(s))return 0;auto z=from_chars(s.data(),s.data()+s.size(),x);return z.ec==errc()&&z.ptr==s.data()+s.size();}
};
int main(int argc,char**argv){
    if(argc<3){cout<<"POINTS 0\n";return 0;}ifstream in(argv[1]);int n;in>>n;vector<int>p(n),target(n);for(int&x:p)in>>x;iota(target.begin(),target.end(),1);
    if(n==3){vector<int>r=p;reverse(r.begin(),r.end());target=min(p,r);}
    R out(argv[2]);long long m;if(!out.num(m)||m<0||m>4LL*n){cout<<"POINTS 0\n";return 0;}
    for(long long z=0;z<m;z++){
        long long x,y;if(!out.num(x)||!out.num(y)||x<=0||y<=0||x+y>=n){cout<<"POINTS 0\n";return 0;}
        vector<int>q;q.reserve(n);q.insert(q.end(),p.end()-y,p.end());q.insert(q.end(),p.begin()+x,p.end()-y);q.insert(q.end(),p.begin(),p.begin()+x);p.swap(q);
    }
    string e;if(out.tok(e)||p!=target){cout<<"POINTS 0\n";return 0;}
    if(m==0){cout<<"POINTS 100\n";return 0;}
    double low=60*max(0.0,(4.0*n-m)/(2.0*n-1));
    double pts=low<=60?low:min(100.0,60+log((2.0*n+1)/m));
    cout<<setprecision(12)<<"POINTS "<<pts<<"\n";
}
