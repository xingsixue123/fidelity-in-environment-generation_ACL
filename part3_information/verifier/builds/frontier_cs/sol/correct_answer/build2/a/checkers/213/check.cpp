#include "../common.hpp"
int main(int argc,char**argv){try{if(argc!=4)throw 1;Reader in(argv[1],10000),out(argv[2],10000000);int n,x,m;if(!in.num(n)||n<1||n>1000)throw 1;vector<int>a(n);for(int &v:a)if(!in.num(v))throw 1;if(!out.num(x)||!out.num(m)||x<1||x>n||m<0||m>230*n)throw 1;
 for(int i=0,l,r,d;i<m;i++){if(!out.num(l)||!out.num(r)||!out.num(d)||l<1||r>n||r-l+1!=x||(d!=0&&d!=1))throw 1;--l;--r;if(d==0)rotate(a.begin()+l,a.begin()+l+1,a.begin()+r+1);else rotate(a.begin()+l,a.begin()+r,a.begin()+r+1);}
 if(!out.end())throw 1;for(int i=0;i<n;i++)if(a[i]!=i+1)throw 1;double low=60*max(0.0,(230.0*n-m)/(207.0*n));points(minimize(m,23*n,low));
 }catch(...){points(0);}}
