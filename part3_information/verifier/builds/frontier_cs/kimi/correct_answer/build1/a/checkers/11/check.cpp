#include <bits/stdc++.h>
using namespace std;
struct R{FILE*f;R(const char*p){f=fopen(p,"rb");}~R(){if(f)fclose(f);}bool tok(string&s){s.clear();if(!f)return 0;int c;do{c=fgetc(f);if(c==EOF)return 0;}while(isspace(c));do{if(s.size()>1000001)return 0;s+=char(c);c=fgetc(f);}while(c!=EOF&&!isspace(c));return 1;}};
int main(int argc,char**argv){
    if(argc<4){cout<<"POINTS 0\n";return 0;}ifstream in(argv[1]);int n,m;if(!(in>>n>>m)){cout<<"POINTS 0\n";return 0;}vector<string>g(n);for(auto&s:g)in>>s;int sr,sc,er,ec;in>>sr>>sc>>er>>ec;sr--;sc--;er--;ec--;
    ifstream rf(argv[3]);string cert;rf>>cert;R out(argv[2]);string s;bool any=out.tok(s),extra=false;if(any){string z;extra=out.tok(z);}if(extra){cout<<"POINTS 0\n";return 0;}
    if(any&&s=="-1"){cout<<"POINTS "<<(cert=="impossible"?100:0)<<"\n";return 0;}if(!any)s="";
    if(cert!="possible"||s.size()>1000000){cout<<"POINTS 0\n";return 0;}for(char c:s)if(string("LRUD").find(c)==string::npos){cout<<"POINTS 0\n";return 0;}
    for(int i=0,j=s.size()-1;i<j;i++,j--)if(s[i]!=s[j]){cout<<"POINTS 0\n";return 0;}
    vector<vector<char>>vis(n,vector<char>(m));int r=sr,c=sc,b=0,covered=0;for(auto&row:g)for(char x:row)b+=x=='1';vis[r][c]=1;covered=1;
    for(char x:s){int rr=r,cc=c;if(x=='U')rr--;if(x=='D')rr++;if(x=='L')cc--;if(x=='R')cc++;if(rr>=0&&rr<n&&cc>=0&&cc<m&&g[rr][cc]=='1'){r=rr;c=cc;if(!vis[r][c]){vis[r][c]=1;covered++;}}}
    if(r!=er||c!=ec||covered!=b){cout<<"POINTS 0\n";return 0;}if(s.empty()){cout<<"POINTS 100\n";return 0;}
    double B=12.0*b*max(n,m),x=s.size(),low=60*max(0.0,2-x/B);double pts=low<=60?low:min(100.0,60+log(B/x));cout<<setprecision(12)<<"POINTS "<<pts<<"\n";
}
