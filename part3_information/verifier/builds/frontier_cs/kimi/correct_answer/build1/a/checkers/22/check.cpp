#include <bits/stdc++.h>
using namespace std;
struct R{FILE*f;bool bad=false;R(const char*p){f=fopen(p,"rb");if(!f)bad=true;}~R(){if(f)fclose(f);}bool tok(string&s){s.clear();if(bad)return 0;int c;do{c=fgetc(f);if(c==EOF)return 0;}while(isspace(c));do{if(s.size()>100000){bad=true;return 0;}s+=char(c);c=fgetc(f);}while(c!=EOF&&!isspace(c));return 1;}bool num(long long&x){string s;if(!tok(s))return 0;auto z=from_chars(s.data(),s.data()+s.size(),x);return z.ec==errc()&&z.ptr==s.data()+s.size();}};
struct DSU{vector<int>p;DSU(int n):p(n){iota(p.begin(),p.end(),0);}int get(int x){return p[x]==x?x:p[x]=get(p[x]);}bool join(int a,int b){a=get(a);b=get(b);if(a==b)return false;p[a]=b;return true;}};
static unsigned long long code(int a,int b){if(a>b)swap(a,b);return (((unsigned long long)a)<<32)|(unsigned)b;}
int main(int argc,char**argv){
    if(argc<3){cout<<"POINTS 0\n";return 0;}ifstream in(argv[1]);int n;if(!(in>>n)){cout<<"POINTS 0\n";return 0;}vector<int>deg(n+1);unordered_set<unsigned long long>need;need.reserve(3*n);
    for(int i=2;i<=n;i++){int p;in>>p;deg[p]++;deg[i]++;need.insert(code(p,i));}vector<int>leaves;for(int i=1;i<=n;i++)if(deg[i]==1)leaves.push_back(i);
    for(int i=0;i<(int)leaves.size();i++)need.insert(code(leaves[i],leaves[(i+1)%leaves.size()]));
    R out(argv[2]);long long kk;if(!out.num(kk)||kk<1||kk>4LL*n){cout<<"POINTS 0\n";return 0;}int k=kk;
    vector<array<int,4>>bag(k);vector<unsigned char>sz(k);vector<int>occ(n+1),inside(n+1);DSU dsu(k);
    for(int i=0;i<k;i++){
        long long z;if(!out.num(z)||z<0||z>4){cout<<"POINTS 0\n";return 0;}sz[i]=z;
        for(int j=0;j<z;j++){long long v;if(!out.num(v)||v<1||v>n){cout<<"POINTS 0\n";return 0;}for(int h=0;h<j;h++)if(bag[i][h]==v){cout<<"POINTS 0\n";return 0;}bag[i][j]=v;occ[v]++;}
        for(int a=0;a<z;a++)for(int b=a+1;b<z;b++)need.erase(code(bag[i][a],bag[i][b]));
    }
    for(int i=0;i<k-1;i++){
        long long a,b;if(!out.num(a)||!out.num(b)||a<1||a>k||b<1||b>k||a==b){cout<<"POINTS 0\n";return 0;}a--;b--;if(!dsu.join(a,b)){cout<<"POINTS 0\n";return 0;}
        for(int x=0;x<sz[a];x++)for(int y=0;y<sz[b];y++)if(bag[a][x]==bag[b][y])inside[bag[a][x]]++;
    }
    string extra;if(out.tok(extra)||!need.empty()){cout<<"POINTS 0\n";return 0;}
    for(int i=1;i<=n;i++)if(occ[i]==0||inside[i]!=occ[i]-1){cout<<"POINTS 0\n";return 0;}
    double low=60*max(0.0,(5.0*n-k)/(2.0*n));double pts=low<=60?low:min(100.0,60+log(3.0*n/k));cout<<setprecision(12)<<"POINTS "<<pts<<"\n";
}
