#include "../common.hpp"
int main(int argc,char**argv){
    if(argc!=4){points(0);return 0;}ifstream in(argv[1]),ref(argv[3]);int n;in>>n;
    vector<long long>a(n),b(n);for(auto&v:a)in>>v;for(auto&v:b)in>>v;
    string status;long long base;if(!(ref>>status>>base)||base<0){points(0);return 0;}
    Reader out(argv[2]);string ans;if(!out.word(ans)){points(0);return 0;}
    if(ans=="No"){points(status=="No"&&out.done()?100:0);return 0;}
    if(ans!="Yes"||status!="Yes"){points(0);return 0;}
    long long m;if(!out.integer(m)||m<0||m>5000000){points(0);return 0;}
    for(long long t=0;t<m;t++){long long i,j;if(!out.integer(i)||!out.integer(j)||i<1||j>n||i>=j){points(0);return 0;}--i;--j;long long ai=a[i],aj=a[j];a[i]=aj-1;a[j]=ai+1;}
    if(!out.done()||a!=b){points(0);return 0;}
    if(base==0){points(m==0?100:0);return 0;}
    points(minscore(m,base,60.0*max(0.0,(2.0*base-m)/base)));
}
