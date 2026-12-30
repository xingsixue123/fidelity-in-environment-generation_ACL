#include "../common.h"
int main(int argc,char**argv){
 if(argc<3)return finish(0);Scanner in(argv[1]),out(argv[2]);int n=rd(in),cas=case_no(argv[1]);
 const int ref[]={0,649,913,1074,1255,1228,1105,805,1024,1104,982,-1,-1,-1,-1,-1,147,503,18,43,2944};
 if(!in.ok||n<2||n>100||cas<1||cas>20)return finish(0);
 vector<long long>a(n),b(n);for(auto &v:a){v=rd(in);if(!in.ok)return finish(0);}for(auto &v:b){v=rd(in);if(!in.ok)return finish(0);}
 string_view ans;if(!out.token(ans))return finish(0);string word(ans);transform(word.begin(),word.end(),word.begin(),[](unsigned char c){return tolower(c);});
 if(word=="no")return finish(out.end()&&ref[cas]<0?100:0);
 if(word!="yes"||ref[cas]<0)return finish(0);
 long long m=rd(out);if(!out.ok||m<0)return finish(0);
 if(ref[cas]==0&&m>0)return finish(0);
 if(ref[cas]>0&&m>=2LL*ref[cas])return finish(0); // this range scores zero
 for(int k=0;k<m;++k){
  long long i=rd(out),j=rd(out);if(!out.ok||i<1||j>n||i>=j)return finish(0);
  --i;--j;long long ai=a[i],aj=a[j];a[i]=aj-1;a[j]=ai+1;
 }
 if(!out.end()||a!=b)return finish(0);
 if(m==0)return finish(100);
 double low=60*max(0.0,(2.0*ref[cas]-m)/ref[cas]);
 return finish(low<=60?low:min(100.0,60+log((double)ref[cas]/m)));
}
