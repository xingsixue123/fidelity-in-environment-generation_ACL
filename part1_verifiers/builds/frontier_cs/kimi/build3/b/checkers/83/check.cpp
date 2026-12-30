#include <bits/stdc++.h>
using namespace std;
int main(int argc,char **argv){
    try{
        if(argc!=4)throw 1;
        ifstream in(argv[1]); int n;if(!(in>>n)||n!=1000000)throw 1;
        long long reference;ifstream ref(argv[3]);if(!(ref>>reference)||reference<=0)throw 1;
        ifstream f(argv[2],ios::binary|ios::ate);if(!f||f.tellg()<0||f.tellg()>12000000)throw 1;
        string s((size_t)f.tellg(),'\0');f.seekg(0);f.read(s.data(),s.size());
        size_t p=0;auto next_int=[&](long long &v)->bool{
            while(p<s.size()&&isspace((unsigned char)s[p]))++p;if(p==s.size())return false;
            size_t b=p;while(p<s.size()&&!isspace((unsigned char)s[p]))++p;
            if(p-b>20)return false;string t=s.substr(b,p-b);char*e=nullptr;errno=0;
            v=strtoll(t.c_str(),&e,10);return !errno&&e==t.c_str()+t.size();
        };
        vector<int> spf(n+1),value(n+1);
        for(int i=2;i<=n;++i)if(!spf[i])for(int j=i;j<=n;j+=i)if(!spf[j])spf[j]=i;
        long long prefix=0,maximum=0;
        for(int i=1;i<=n;++i){
            long long v;if(!next_int(v)||(v!=1&&v!=-1))throw 1;value[i]=(int)v;
            if(i==1){if(v!=1)throw 1;}
            else if(value[i]!=value[spf[i]]*value[i/spf[i]])throw 1;
            prefix+=v;maximum=max(maximum,llabs(prefix));
        }
        while(p<s.size()&&isspace((unsigned char)s[p]))++p;if(p!=s.size())throw 1;
        double low=60.0*reference/maximum;
        double points=low<=60?low:min(100.0,60+log((double)reference/maximum));
        cout<<setprecision(12)<<"POINTS "<<points<<'\n';
    }catch(...){cout<<"POINTS 0\n";}
}
