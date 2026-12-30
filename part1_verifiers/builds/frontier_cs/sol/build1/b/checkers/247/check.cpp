#include "../common.h"
int main(int argc,char**argv){
 if(argc!=4)reject();ifstream in(argv[1]);int n;if(!(in>>n)||n<2||n>100)reject();
 vector<long long>a(n),b(n);long long sa=0,sb=0;
 for(auto &v:a){if(!(in>>v))reject();sa+=v;}for(auto &v:b){if(!(in>>v))reject();sb+=v;}
 bool possible=sa==sb;
 if(n==2)possible=a==b||(vector<long long>{a[1]-1,a[0]+1}==b);
 Scan o(argv[2]);string_view ans;if(!o.next(ans))reject();
 if(ans=="No"){o.finish();award(possible?0:100);return 0;}
 if(ans!="Yes"||!possible)reject();
 long long m=o.integer();if(m<0||m>2000000)reject();
 for(int k=0;k<m;k++){long long i=o.integer(),j=o.integer();if(i<1||i>=j||j>n)reject();
  long long x=a[i-1],y=a[j-1];a[i-1]=y-1;a[j-1]=x+1;
 }
 o.finish();if(a!=b)reject();if(m==0){award(100);return 0;}
 double std=refreal(argv[3]);if(std<=0){award(0);return 0;}
 double low=60*max(0.0,(2*std-m)/std);
 award(low<=60?low:min(100.0,60+log(std/m)));
}
