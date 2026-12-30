#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    try{
        if(argc!=4)throw 1;ifstream in(argv[1]);int n;if(!(in>>n)||n<2||n>100)throw 1;
        vector<long long>a(n),b(n);for(auto&v:a)if(!(in>>v))throw 1;for(auto&v:b)if(!(in>>v))throw 1;
        long long reference;ifstream ref(argv[3]);if(!(ref>>reference)||reference<0)throw 1;
        bool possible=accumulate(a.begin(),a.end(),0LL)==accumulate(b.begin(),b.end(),0LL);
        if(n==2)possible=(a==b)||(a[0]==b[1]-1&&a[1]==b[0]+1);
        ifstream f(argv[2]);string answer;if(!(f>>answer))throw 1;
        if(!possible){string extra;if(answer!="No"||(f>>extra))throw 1;cout<<"POINTS 100\n";return 0;}
        if(answer!="Yes")throw 1;long long m;if(!(f>>m)||m<0)throw 1;
        if((reference==0&&m>0)||(reference>0&&m>=2*reference)){cout<<"POINTS 0\n";return 0;}
        for(long long k=0;k<m;++k){long long i,j;if(!(f>>i>>j)||i<1||j<=i||j>n)throw 1;--i;--j;
            long long old=a[i];a[i]=a[j]-1;a[j]=old+1;}
        string extra;if(a!=b||(f>>extra))throw 1;
        double points;if(m==0)points=100;
        else{double low=60*max(0.0,(2.0*reference-m)/reference);points=low<=60?low:min(100.0,60+log((double)reference/m));}
        cout<<setprecision(12)<<"POINTS "<<points<<'\n';
    }catch(...){cout<<"POINTS 0\n";}
}
