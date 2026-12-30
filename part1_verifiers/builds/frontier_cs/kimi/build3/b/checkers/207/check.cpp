#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    try{
        if(argc!=4)throw 1;ifstream in(argv[1]);int n,m;if(!(in>>n)||n<1)throw 1;
        vector<int>a(n);for(int&v:a)if(!(in>>v))throw 1;if(!(in>>m)||m<1)throw 1;
        vector<pair<int,int>>jerry(m);for(auto&[u,v]:jerry)if(!(in>>u>>v))throw 1;
        long long B,H;ifstream ref(argv[3]);if(!(ref>>B>>H)||B<0||H<0)throw 1;
        ifstream f(argv[2],ios::binary|ios::ate);if(!f||f.tellg()<0||f.tellg()>25000000)throw 1;
        string s((size_t)f.tellg(),'\0');f.seekg(0);f.read(s.data(),s.size());size_t p=0;
        auto integer=[&](long long&v){while(p<s.size()&&isspace((unsigned char)s[p]))++p;if(p==s.size())return false;
            size_t b=p;while(p<s.size()&&!isspace((unsigned char)s[p]))++p;if(p-b>40)return false;
            string t=s.substr(b,p-b);char*e=nullptr;errno=0;v=strtoll(t.c_str(),&e,10);return !errno&&e==t.c_str()+t.size();};
        long long rounds;if(!integer(rounds)||rounds<0||rounds>m)throw 1;
        __int128 sum=0;
        for(long long k=0;k<rounds;++k){
            long long u,v;if(!integer(u)||!integer(v)||u<0||u>=n||v<0||v>=n)throw 1;
            swap(a[jerry[k].first],a[jerry[k].second]);swap(a[u],a[v]);sum+=llabs(u-v);
        }
        long long claimed;if(!integer(claimed)||claimed<0)throw 1;
        while(p<s.size()&&isspace((unsigned char)s[p]))++p;if(p!=s.size())throw 1;
        if(!is_sorted(a.begin(),a.end()))throw 1;
        __int128 value=(__int128)rounds*sum;if(value>LLONG_MAX||claimed!=(long long)value)throw 1;
        double points;
        if(value==0)points=100;
        else{
            double low=(B>H)?(double)(60*max((long double)0,((long double)B-(long double)value)/(B-H))):0;
            points=low<=60?low:(double)min((long double)100,60+log((long double)H/(long double)value));
        }
        cout<<setprecision(12)<<"POINTS "<<points<<'\n';
    }catch(...){cout<<"POINTS 0\n";}
}
