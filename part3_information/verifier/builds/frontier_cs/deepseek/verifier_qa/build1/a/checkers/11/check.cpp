#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    string data; size_t pos=0; bool truncated=false;
    explicit Scanner(const string& path, size_t cap=8u*1024*1024){
        FILE* f=fopen(path.c_str(),"rb"); if(!f) return;
        fseek(f,0,SEEK_END); long sz=ftell(f); fseek(f,0,SEEK_SET);
        if(sz<0){fclose(f);return;}
        if((size_t)sz>cap){truncated=true; sz=(long)cap;}
        data.resize((size_t)sz); size_t rd=fread(data.data(),1,(size_t)sz,f); data.resize(rd); fclose(f);
    }
    void skip(){while(pos<data.size()&&isspace((unsigned char)data[pos]))pos++;}
    bool eof(){skip();return pos>=data.size();}
    bool nextToken(string&t){ skip(); if(pos>=data.size())return false; size_t i=pos; while(i<data.size()&&!isspace((unsigned char)data[i]))i++; t=data.substr(pos,i-pos); pos=i; return true; }
    bool nextInt(long long&v){
        skip(); if(pos>=data.size())return false; size_t i=pos; int sign=1;
        if(data[i]=='+'||data[i]=='-'){if(data[i]=='-')sign=-1;i++;}
        if(i>=data.size()||!isdigit((unsigned char)data[i]))return false;
        long long x=0;
        while(i<data.size()&&isdigit((unsigned char)data[i])){if(x>(LLONG_MAX-9)/10)return false;x=x*10+(data[i]-'0');i++;}
        v=sign*x;pos=i;return true;
    }
};

int main(int argc,char**argv){
    if(argc<3){printf("POINTS 0\n");return 0;}
    try{
        Scanner in(argv[1]);
        Scanner out(argv[2], 8u*1024*1024);
        if(out.truncated){printf("POINTS 0\n");return 0;}
        long long n,m; if(!in.nextInt(n)||!in.nextInt(m)||n<1||n>30||m<1||m>30){printf("POINTS 0\n");return 0;}
        vector<string> g(n);
        for(long long i=0;i<n;i++){ if(!in.nextToken(g[i])||(long long)g[i].size()!=m){printf("POINTS 0\n");return 0;} }
        long long sr,sc,er,ec; if(!in.nextInt(sr)||!in.nextInt(sc)||!in.nextInt(er)||!in.nextInt(ec)){printf("POINTS 0\n");return 0;}
        if(sr<1||sr>n||sc<1||sc>m||er<1||er>n||ec<1||ec>m){printf("POINTS 0\n");return 0;}
        int SX=(int)sr-1,SY=(int)sc-1,EX=(int)er-1,EY=(int)ec-1;
        if(g[SX][SY]!='1'||g[EX][EY]!='1'){printf("POINTS 0\n");return 0;}
        long long blanks=0; for(auto&s:g) for(char c:s) if(c=='1') blanks++;
        vector<vector<char>> vis(n, vector<char>(m,0));
        queue<pair<int,int>> qu; qu.push({SX,SY}); vis[SX][SY]=1;
        int dx[4]={-1,1,0,0}, dy[4]={0,0,-1,1};
        while(!qu.empty()){ auto [x,y]=qu.front();qu.pop(); for(int d=0;d<4;d++){int nx=x+dx[d],ny=y+dy[d]; if(nx>=0&&nx<n&&ny>=0&&ny<m&&g[nx][ny]=='1'&&!vis[nx][ny]){vis[nx][ny]=1;qu.push({nx,ny});}} }
        bool allReach=true;
        for(int i=0;i<n;i++) for(int j=0;j<m;j++) if(g[i][j]=='1'&&!vis[i][j]) allReach=false;
        bool possible = allReach && vis[EX][EY];

        // extract first line (only strip a trailing CR)
        string s; size_t nl=out.data.find('\n');
        if(nl==string::npos) s=out.data; else s=out.data.substr(0,nl);
        // verify remaining lines are blank
        bool extraNonBlank=false;
        size_t start = (nl==string::npos)? out.data.size() : nl+1;
        size_t i=start;
        while(i<out.data.size()){
            size_t j=out.data.find('\n', i);
            if(j==string::npos) j=out.data.size();
            string line=out.data.substr(i,j-i);
            while(!line.empty() && line.back()=='\r') line.pop_back();
            for(char ch:line) if(!isspace((unsigned char)ch)){extraNonBlank=true;break;}
            if(extraNonBlank)break;
            i=j+1;
        }
        if(extraNonBlank){printf("POINTS 0\n");return 0;}
        if(!s.empty() && s.back()=='\r') s.pop_back();

        double B=12.0*(double)blanks*(double)max(n,m);
        if(s=="-1"){
            if(!possible){ printf("POINTS 100.000000\n"); }
            else { printf("POINTS 0\n"); }
            return 0;
        }
        // treat s as the move string
        if(s.size()>1000000ULL){printf("POINTS 0\n");return 0;}
        size_t L=s.size();
        for(size_t a=0;a<L/2;a++) if(s[a]!=s[L-1-a]){printf("POINTS 0\n");return 0;}
        vector<vector<char>> seen(n, vector<char>(m,0));
        int x=SX,y=SY; seen[x][y]=1;
        for(char c:s){
            int nx=x,ny=y;
            if(c=='L')ny--; else if(c=='R')ny++; else if(c=='U')nx--; else if(c=='D')nx++;
            else { nx=x; ny=y; }
            if(nx<0||nx>=n||ny<0||ny>=m||g[nx][ny]!='1'){ nx=x; ny=y; }
            x=nx; y=ny; seen[x][y]=1;
        }
        if(x!=EX||y!=EY){printf("POINTS 0\n");return 0;}
        long long seenCount=0; for(auto&row:seen) for(char c:row) if(c) seenCount++;
        if(seenCount!=blanks){printf("POINTS 0\n");return 0;}
        double xx=(double)L;
        double P;
        if(xx==0) P=100.0;
        else {
            double Lb=60.0*max(0.0,2.0-xx/B);
            if(Lb<=60.0) P=Lb;
            else { double r=B/xx; P=60.0+log(r); if(P>100.0)P=100.0; }
        }
        if(!std::isfinite(P))P=0;
        if(P<0)P=0;
        if(P>100)P=100;
        printf("POINTS %.6f\n",P);
    }catch(...){printf("POINTS 0\n");}
    return 0;
}
