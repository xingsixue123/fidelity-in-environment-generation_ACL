#include "../common.h"
int main(int argc,char**argv){
 if(argc<3)return finish(0);Scanner in(argv[1]),out(argv[2]);int n=rd(in);long long mm=rd(out);int caseid=case_no(argv[1]);
 const int ref[]={0,2048,2048,2048,2048,2404,2048,2048,2048,2048,2294};
 if(!in.ok||!out.ok||n<1||caseid<1||caseid>10||mm<0||mm>n||mm*(mm-1)/2>=(1<<24))return finish(0);
 int m=mm;
 vector<int> a(m);vector<uint8_t> seen(n+1);
 for(int &v:a){long long t=rd(out);if(!out.ok||t<1||t>n||seen[t])return finish(0);v=t;seen[t]=1;}
 if(!out.end())return finish(0);
 vector<uint8_t> xor_seen(1<<24);
 for(int i=0;i<m;++i)for(int j=0;j<i;++j){int x=a[i]^a[j];if(xor_seen[x])return finish(0);xor_seen[x]=1;}
 return finish(max_score(m,ref[caseid]));
}
