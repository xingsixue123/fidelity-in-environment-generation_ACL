#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    try{
        if(argc!=4)throw 1;ifstream in(argv[1]);int n,m;if(!(in>>n>>m)||n<2||m<1)throw 1;
        vector<pair<int,int>>edges(m);for(auto&[u,v]:edges){if(!(in>>u>>v))throw 1;--u;--v;}
        long long reference;ifstream ref(argv[3]);if(!(ref>>reference)||reference<=0)throw 1;
        ifstream f(argv[2],ios::binary|ios::ate);if(!f||f.tellg()<0||f.tellg()>1000000)throw 1;
        string s((size_t)f.tellg(),'\0');f.seekg(0);f.read(s.data(),s.size());
        size_t p=0;vector<unsigned char>selected(n);long long count=0;
        auto integer=[&](long long&v){while(p<s.size()&&isspace((unsigned char)s[p]))++p;if(p==s.size())return false;
            size_t b=p;while(p<s.size()&&!isspace((unsigned char)s[p]))++p;if(p-b>30)return false;
            string t=s.substr(b,p-b);char*e=nullptr;errno=0;v=strtoll(t.c_str(),&e,10);return !errno&&e==t.c_str()+t.size();};
        for(int i=0;i<n;++i){
            long long v;if(!integer(v)||(v!=0&&v!=1))throw 1;selected[i]=(unsigned char)v;count+=v;
        }
        while(p<s.size()&&isspace((unsigned char)s[p]))++p;if(p!=s.size())throw 1;
        for(auto[u,v]:edges)if(selected[u]&&selected[v])throw 1;
        double low=60.0*count/reference;double points=low<=60?max(0.0,low):min(100.0,60+log((double)count/reference));
        cout<<setprecision(12)<<"POINTS "<<points<<'\n';
    }catch(...){cout<<"POINTS 0\n";}
}
