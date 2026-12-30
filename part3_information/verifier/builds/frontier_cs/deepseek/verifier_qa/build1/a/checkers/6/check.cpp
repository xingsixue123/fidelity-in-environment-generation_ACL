#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    string data; size_t pos=0;
    explicit Scanner(const string& path, size_t cap=64u*1024*1024){
        FILE* f=fopen(path.c_str(),"rb"); if(!f) return;
        fseek(f,0,SEEK_END); long sz=ftell(f); fseek(f,0,SEEK_SET);
        if(sz<0){fclose(f);return;}
        if((size_t)sz>cap) sz=(long)cap;
        data.resize((size_t)sz); size_t rd=fread(data.data(),1,(size_t)sz,f); data.resize(rd); fclose(f);
    }
    void skip(){while(pos<data.size()&&isspace((unsigned char)data[pos]))pos++;}
    bool eof(){skip();return pos>=data.size();}
    bool nextInt(long long&v){
        skip(); if(pos>=data.size())return false; size_t i=pos; int sign=1;
        if(data[i]=='+'||data[i]=='-'){if(data[i]=='-')sign=-1;i++;}
        if(i>=data.size()||!isdigit((unsigned char)data[i]))return false;
        long long x=0;
        while(i<data.size()&&isdigit((unsigned char)data[i])){ if(x>(LLONG_MAX-9)/10)return false; x=x*10+(data[i]-'0');i++;}
        v=sign*x;pos=i;return true;
    }
};

int main(int argc,char**argv){
    if(argc<3){printf("POINTS 0\n");return 0;}
    try{
        Scanner in(argv[1]), out(argv[2], 64u*1024*1024);
        long long T;
        if(!in.nextInt(T)||T<0||T>1000000){printf("POINTS 0\n");return 0;}
        double total=0;
        for(long long tc=0;tc<T;tc++){
            long long N,M;
            if(!in.nextInt(N)||!in.nextInt(M)||N<1||N>40||M<0){printf("POINTS 0\n");return 0;}
            vector<vector<char>> adj(N+1, vector<char>(N+1,0));
            vector<pair<int,int>> edges;
            for(long long i=0;i<M;i++){
                long long a,b; if(!in.nextInt(a)||!in.nextInt(b)||a<1||a>N||b<1||b>N||a==b){printf("POINTS 0\n");return 0;}
                adj[a][b]=adj[b][a]=1; edges.push_back({(int)a,(int)b});
            }
            long long K;
            if(!out.nextInt(K)||K<1||K>240){printf("POINTS 0\n");return 0;}
            for(long long i=0;i<K;i++){ long long q; if(!out.nextInt(q)||q!=K){printf("POINTS 0\n");return 0;} }
            vector<vector<int>> g(K, vector<int>(K));
            vector<char> colors(N+1,0);
            for(long long i=0;i<K;i++) for(long long j=0;j<K;j++){
                long long c; if(!out.nextInt(c)||c<1||c>N){printf("POINTS 0\n");return 0;}
                g[(size_t)i][(size_t)j]=(int)c; colors[c]=1;
            }
            for(long long c=1;c<=N;c++) if(!colors[c]){printf("POINTS 0\n");return 0;}
            vector<vector<char>> seen(N+1, vector<char>(N+1,0));
            for(long long i=0;i<K;i++) for(long long j=0;j<K;j++){
                int c=g[(size_t)i][(size_t)j];
                if(i+1<K){ int d=g[(size_t)(i+1)][(size_t)j]; if(d!=c){int u=min(c,d),v=max(c,d); if(!adj[u][v]){printf("POINTS 0\n");return 0;} seen[u][v]=1;} }
                if(j+1<K){ int d=g[(size_t)i][(size_t)(j+1)]; if(d!=c){int u=min(c,d),v=max(c,d); if(!adj[u][v]){printf("POINTS 0\n");return 0;} seen[u][v]=1;} }
            }
            for(auto &e:edges){int u=e.first,v=e.second; if(u>v)swap(u,v); if(!seen[u][v]){printf("POINTS 0\n");return 0;}}
            double x=(double)K, nn=(double)N;
            double L=60.0*max(0.0,(6.0-x/nn)/4.5);
            double P;
            if(L<=60.0) P=L;
            else { double r=1.5*nn/x; P=60.0+log(r); if(P>100.0)P=100.0; }
            if(P<0)P=0;
        if(P>100)P=100;
            total+=P;
        }
        if(!out.eof()){printf("POINTS 0\n");return 0;}
        printf("POINTS %.6f\n", total/(double)max(1LL,T));
    }catch(...){printf("POINTS 0\n");}
    return 0;
}
