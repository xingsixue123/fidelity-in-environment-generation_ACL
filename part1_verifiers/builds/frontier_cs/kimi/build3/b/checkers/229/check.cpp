#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    try{
        if(argc!=4)throw 1;ifstream in(argv[1]);int n;long long x;if(!(in>>n>>x)||n<1||x<0)throw 1;
        vector<long long>a(n);for(auto&v:a)if(!(in>>v))throw 1;
        ifstream f(argv[2],ios::binary|ios::ate);if(!f||f.tellg()<0||f.tellg()>1000000)throw 1;
        string s((size_t)f.tellg(),'\0');f.seekg(0);f.read(s.data(),s.size());size_t p=0;
        auto integer=[&](long long&v){while(p<s.size()&&isspace((unsigned char)s[p]))++p;if(p==s.size())return false;
            size_t b=p;while(p<s.size()&&!isspace((unsigned char)s[p]))++p;if(p-b>40)return false;
            string t=s.substr(b,p-b);char*e=nullptr;errno=0;v=strtoll(t.c_str(),&e,10);return !errno&&e==t.c_str()+t.size();};
        long long claimed;if(!integer(claimed))throw 1;
        for(int k=0;k<10;++k){long long l,r,d;if(!integer(l)||!integer(r)||!integer(d)||l<1||r<l||r>n||d < -x||d>x)throw 1;
            --l;--r;for(long long i=l;i<=r;++i)a[i]+=d;}
        while(p<s.size()&&isspace((unsigned char)s[p]))++p;if(p!=s.size())throw 1;
        vector<long long>tails;for(long long v:a){auto it=lower_bound(tails.begin(),tails.end(),v);if(it==tails.end())tails.push_back(v);else *it=v;}
        long long length=tails.size();if(claimed!=length)throw 1;
        double low=100.0*length/n;double points=low<=60?max(0.0,low):min(100.0,60+log(length/(.6*n)));
        cout<<setprecision(12)<<"POINTS "<<points<<'\n';
    }catch(...){cout<<"POINTS 0\n";}
}
