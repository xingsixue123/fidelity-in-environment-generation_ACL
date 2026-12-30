#include "common.hpp"
int main(int argc,char**argv){
    if(argc<3){points(0);return 0;}ifstream f(argv[1]);int n;f>>n;vector<long long>a(n),b(n);for(auto &v:a)f>>v;for(auto &v:b)f>>v;
    Tokens t(argv[2]);string first;if(!t.get(first)){points(0);return 0;}for(char &c:first)c=tolower((unsigned char)c);
    long long sa=accumulate(a.begin(),a.end(),0LL),sb=accumulate(b.begin(),b.end(),0LL);
    if(first=="no"){points(sa!=sb&&t.end()?100:0);return 0;}
    if(first!="yes"){points(0);return 0;}
    long long m;if(!t.integer(m)||m<0||m>1000000){points(0);return 0;}
    for(int k=0;k<m;k++){long long i,j;if(!t.integer(i)||!t.integer(j)||i<1||j>n||i>=j){points(0);return 0;}long long x=a[i-1],y=a[j-1];a[i-1]=y-1;a[j-1]=x+1;}
    if(!t.end()||a!=b){points(0);return 0;}
    static int R[]={649,913,1074,1255,1228,1105,805,1024,1104,982,0,0,0,0,0,147,503,18,43,2944};
    int id=case_number(argv[1]);if(id<1||id>20){points(0);return 0;}
    if(m==0){points(100);return 0;}if(R[id-1]==0){points(0);return 0;}
    double low=60*max(0.,(2.*R[id-1]-m)/R[id-1]);
    points(low<=60?low:min(100.,60+log((double)R[id-1]/m)));
}
