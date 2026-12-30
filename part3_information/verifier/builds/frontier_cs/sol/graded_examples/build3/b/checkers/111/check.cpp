#include "../common.h"
int main(int argc,char**argv){
 if(argc<4){points(0);return 0;} ifstream in(argv[1]),ref(argv[3]); int n,R;if(!(in>>n)||!(ref>>R)||R<=0){points(0);return 0;}
 Tokens o(argv[2]);long long m;if(!o.integer(m)||m<0||m>n||m>5793||m<floor(sqrt(n/2.0))){points(0);return 0;}
 vector<int> a; a.reserve(m);unordered_set<int> seen;
 for(int i=0;i<m;i++){long long x;if(!o.integer(x)||x<1||x>n||!seen.insert(x).second){points(0);return 0;}a.push_back(x);}
 if(!o.end()){points(0);return 0;}
 vector<unsigned char> xs(1<<21);
 for(int i=0;i<m;i++)for(int j=0;j<i;j++){unsigned v=a[i]^a[j],byte=v>>3,bit=1u<<(v&7);if(xs[byte]&bit){points(0);return 0;}xs[byte]|=bit;}
 points(maxscore(m,R,60.0*m/R));
}
