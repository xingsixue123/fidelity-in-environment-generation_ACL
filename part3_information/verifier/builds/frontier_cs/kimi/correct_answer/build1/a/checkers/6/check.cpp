#include <bits/stdc++.h>
using namespace std;

struct Reader {
    FILE *f; bool bad=false;
    Reader(const char *p){f=fopen(p,"rb"); if(!f) bad=true;}
    ~Reader(){if(f) fclose(f);}
    bool token(string &s){
        s.clear(); if(bad) return false; int c;
        do {c=fgetc(f); if(c==EOF) return false;} while(isspace(c));
        do {
            if(s.size()>1000000){bad=true;return false;}
            s.push_back(char(c)); c=fgetc(f);
        } while(c!=EOF && !isspace(c));
        return true;
    }
    bool integer(long long &v){
        string s; if(!token(s)) return false;
        auto r=from_chars(s.data(),s.data()+s.size(),v);
        return r.ec==errc() && r.ptr==s.data()+s.size();
    }
};

int main(int argc,char **argv){
    if(argc<3){cout<<"POINTS 0\n";return 0;}
    ifstream in(argv[1]); int T; if(!(in>>T)||T<1){cout<<"POINTS 0\n";return 0;}
    Reader out(argv[2]); double total=0;
    for(int tc=0;tc<T;tc++){
        int N,M; in>>N>>M; vector<pair<int,int>> edges(M);
        vector<vector<bool>> adj(N+1,vector<bool>(N+1));
        for(auto &[a,b]:edges){in>>a>>b;adj[a][b]=adj[b][a]=true;}
        long long K; if(!out.integer(K)||K<1||K>240){cout<<"POINTS 0\n";return 0;}
        vector<long long> q(K);
        for(auto &x:q) if(!out.integer(x)||x!=K){cout<<"POINTS 0\n";return 0;}
        vector<vector<int>> c(K,vector<int>(K));
        vector<char> seen(N+1);
        for(auto &row:c) for(int &x:row){
            long long v;if(!out.integer(v)||v<1||v>N){cout<<"POINTS 0\n";return 0;}
            x=v;seen[x]=1;
        }
        for(int i=1;i<=N;i++)if(!seen[i]){cout<<"POINTS 0\n";return 0;}
        vector<vector<bool>> witnessed=adj;
        for(int i=0;i<K;i++)for(int j=0;j<K;j++){
            for(auto [di,dj]:vector<pair<int,int>>{{1,0},{0,1}}){
                int ii=i+di,jj=j+dj;if(ii>=K||jj>=K)continue;
                int a=c[i][j],b=c[ii][jj];
                if(a!=b && !adj[a][b]){cout<<"POINTS 0\n";return 0;}
                if(a!=b) witnessed[a][b]=witnessed[b][a]=false;
            }
        }
        for(auto [a,b]:edges)if(witnessed[a][b]){cout<<"POINTS 0\n";return 0;}
        double low=60*max(0.0,(6.0-double(K)/N)/4.5);
        total += low<=60?low:min(100.0,60+log(1.5*N/K));
    }
    string extra;if(out.token(extra)){cout<<"POINTS 0\n";return 0;}
    cout<<setprecision(12)<<"POINTS "<<total/T<<"\n";
}
