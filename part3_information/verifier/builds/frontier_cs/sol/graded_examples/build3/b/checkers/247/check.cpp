#include "../common.h"
int main(int argc,char**argv){
 if(argc<4){points(0);return 0;}ifstream in(argv[1]),ref(argv[3]);int n;if(!(in>>n)||n<2||n>100){points(0);return 0;}
 vector<long long>a(n),b(n);for(auto &x:a)in>>x;for(auto &x:b)in>>x;
 long long sa=accumulate(a.begin(),a.end(),0LL),sb=accumulate(b.begin(),b.end(),0LL);
 Tokens o(argv[2]);auto head=o.next();if(!o.ok){points(0);return 0;}
 if(head=="No") {
  bool possible=sa==sb;
  if(n==2){auto t=a;t[0]=a[1]-1;t[1]=a[0]+1;possible=(a==b||t==b);}
  points(o.end()&&!possible?100:0);return 0;
 }
 if(head!="Yes"){points(0);return 0;}
 long long m;if(!o.integer(m)||m<0||m>10000000){points(0);return 0;}
 for(int k=0;k<m;k++){
  long long i,j;if(!o.integer(i)||!o.integer(j)||i<1||j>n||i>=j){points(0);return 0;}
  --i;--j;long long x=a[i],y=a[j];a[i]=y-1;a[j]=x+1;
 }
 if(!o.end()||a!=b){points(0);return 0;}
 if(m==0){points(100);return 0;}
 double stdm;if(!(ref>>stdm)||stdm<=0){points(0);return 0;}
 points(minscore(m,stdm,60*max(0.0,(2*stdm-m)/stdm)));
}
