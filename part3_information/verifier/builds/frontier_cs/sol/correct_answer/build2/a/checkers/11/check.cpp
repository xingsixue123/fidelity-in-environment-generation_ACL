#include "../common.hpp"
int main(int argc,char**argv){try{if(argc!=4)throw 1;Reader in(argv[1],10000),out(argv[2],1000005);int n,m,sr,sc,er,ec;if(!in.num(n)||!in.num(m))throw 1;vector<string> g(n);int b=0;for(auto &row:g){if(!in.token(row))throw 1;for(char c:row)b+=c=='1';}if(!in.num(sr)||!in.num(sc)||!in.num(er)||!in.num(ec))throw 1;--sr;--sc;--er;--ec;
 auto id=[&](int r,int c){return r*m+c;};vector<bool> vis(n*m);queue<int> q;q.push(id(sr,sc));vis[id(sr,sc)]=1;int reach=0;int dr[]={-1,1,0,0},dc[]={0,0,-1,1};while(!q.empty()){int z=q.front();q.pop();reach++;for(int d=0;d<4;d++){int r=z/m+dr[d],c=z%m+dc[d];if(r>=0&&r<n&&c>=0&&c<m&&g[r][c]=='1'&&!vis[id(r,c)]){vis[id(r,c)]=1;q.push(id(r,c));}}}
 string s=out.s;while(!s.empty()&&(s.back()=='\n'||s.back()=='\r'))s.pop_back();
 if(s=="-1"){points(reach==b&&vis[id(er,ec)]?0:100);return 0;}
 if(s.size()>1000000||s.find_first_not_of("LRUD")!=string::npos)throw 1;
 if(!equal(s.begin(),s.begin()+s.size()/2,s.rbegin()))throw 1;
 vector<bool> used(n*m);int r=sr,c=sc;used[id(r,c)]=1;int count=1;
 for(char ch:s){int d=ch=='U'?0:ch=='D'?1:ch=='L'?2:3;int nr=r+dr[d],nc=c+dc[d];if(nr>=0&&nr<n&&nc>=0&&nc<m&&g[nr][nc]=='1')r=nr,c=nc;int z=id(r,c);if(!used[z])used[z]=1,count++;}
 if(r!=er||c!=ec||count!=b)throw 1;double B=12.0*b*max(n,m);double low=60*max(0.0,2-s.size()/B);points(minimize(s.size(),B,low));
 }catch(...){points(0);}}
