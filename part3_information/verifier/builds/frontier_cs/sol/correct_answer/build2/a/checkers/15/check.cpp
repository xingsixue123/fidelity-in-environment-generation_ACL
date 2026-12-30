#include "../common.hpp"
int main(int argc,char**argv){try{if(argc!=4)throw 1;Reader in(argv[1],10000),out(argv[2],1000000);int n,m;if(!in.num(n)||n<3||n>1000)throw 1;vector<int>a(n);for(int &v:a)if(!in.num(v))throw 1;vector<int>orig=a;
 if(!out.num(m)||m<0||m>4*n)throw 1;
 for(int i=0,x,y;i<m;i++){if(!out.num(x)||!out.num(y)||x<1||y<1||x+y>=n)throw 1;vector<int> b;b.reserve(n);b.insert(b.end(),a.end()-y,a.end());b.insert(b.end(),a.begin()+x,a.end()-y);b.insert(b.end(),a.begin(),a.begin()+x);a.swap(b);}
 if(!out.end())throw 1;
 if(n==3){vector<int> other=orig;swap(other[0],other[2]);if(a!=min(orig,other))throw 1;}
 else for(int i=0;i<n;i++)if(a[i]!=i+1)throw 1;
 double low=60*max(0.0,(4.0*n-m)/(2*n-1));points(minimize(m,2*n+1,low));
 }catch(...){points(0);}}
