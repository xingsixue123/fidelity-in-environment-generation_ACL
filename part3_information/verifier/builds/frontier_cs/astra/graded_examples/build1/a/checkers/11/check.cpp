#include "common.hpp"
double check(int argc,char **argv){
    require(argc==4);Reader in(argv[1]),out(argv[2],1000100);int n=in.integer(1,30),m=in.integer(1,30),b=0;
    vector<string>a(n);for(auto &s:a){s=in.token(30);require(s.size()==size_t(m));b+=count(s.begin(),s.end(),'1');}
    int sr=in.integer(1,n)-1,sc=in.integer(1,m)-1,er=in.integer(1,n)-1,ec=in.integer(1,m)-1;
    string s;out.line(s,1000000);out.end();
    vector<vector<bool>>vis(n,vector<bool>(m));vis[sr][sc]=true;
    int dr[]={0,0,-1,1},dc[]={-1,1,0,0};string dirs="LRUD";
    if(s=="-1"){
        vector<pair<int,int>>q{{sr,sc}};
        for(size_t i=0;i<q.size();i++)for(int d=0;d<4;d++){
            int r=q[i].first+dr[d],c=q[i].second+dc[d];
            if(r>=0&&r<n&&c>=0&&c<m&&a[r][c]=='1'&&!vis[r][c]){vis[r][c]=true;q.push_back({r,c});}
        }
        require(int(q.size())<b);return 100;
    }
    require(equal(s.begin(),s.end(),s.rbegin()));int r=sr,c=sc,seen=1;
    for(char x:s){size_t d=dirs.find(x);require(d<4);int rr=r+dr[d],cc=c+dc[d];
        if(rr>=0&&rr<n&&cc>=0&&cc<m&&a[rr][cc]=='1'){r=rr;c=cc;if(!vis[r][c]){vis[r][c]=true;++seen;}}
    }
    require(r==er&&c==ec&&seen==b);double B=12.0*b*max(n,m),x=s.size();
    return minimizing(x,B,60*max(0.0,2-x/B));
}
int main(int argc,char **argv){try{points(check(argc,argv));}catch(...){points(0);}}
