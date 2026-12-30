#include <bits/stdc++.h>
using namespace std;
struct Scanner{
    string s;size_t p=0;explicit Scanner(string x):s(move(x)){}
    bool integer(long long&v){while(p<s.size()&&isspace((unsigned char)s[p]))++p;if(p==s.size())return false;
        size_t b=p;while(p<s.size()&&!isspace((unsigned char)s[p]))++p;if(p-b>30)return false;
        string t=s.substr(b,p-b);char*e=nullptr;errno=0;v=strtoll(t.c_str(),&e,10);return !errno&&e==t.c_str()+t.size();}
    void while_space(){while(p<s.size()&&isspace((unsigned char)s[p]))++p;}
};
int main(int argc,char**argv){
    try{
        if(argc!=4)throw 1;ifstream in(argv[1]);long long n;if(!(in>>n)||n<1||n>10000000)throw 1;
        long long reference;ifstream ref(argv[3]);if(!(ref>>reference)||reference<=0)throw 1;
        ifstream f(argv[2],ios::binary|ios::ate);if(!f||f.tellg()<0||f.tellg()>20000000)throw 1;
        string data((size_t)f.tellg(),'\0');f.seekg(0);f.read(data.data(),data.size());Scanner sc(move(data));
        long long required=floor(sqrt((double)n/2.0));while((required+1)*(required+1)<=n/2)++required;while(required*required>n/2)--required;
        long long m;if(!sc.integer(m)||m<required||m<0||m>n)throw 1;
        int bits=0;while((1LL<<bits)<=n)++bits;long long xor_values=(1LL<<bits)-1;
        if(m>0&&m*(m-1)/2>xor_values)throw 1;
        vector<int>a(m);vector<unsigned char>used(n+1);
        for(int&i:a){long long v;if(!sc.integer(v)||v<1||v>n||used[v])throw 1;i=(int)v;used[v]=1;}
        sc.while_space();if(sc.p!=sc.s.size())throw 1;
        vector<unsigned int>values;values.reserve(m*(m-1)/2);
        for(long long i=0;i<m;++i)for(long long j=0;j<i;++j)values.push_back(a[i]^a[j]);
        sort(values.begin(),values.end());if(adjacent_find(values.begin(),values.end())!=values.end())throw 1;
        double low=60.0*m/reference;double points=low<=60?low:min(100.0,60+log((double)m/reference));
        cout<<setprecision(12)<<"POINTS "<<points<<'\n';
    }catch(...){cout<<"POINTS 0\n";}
}
