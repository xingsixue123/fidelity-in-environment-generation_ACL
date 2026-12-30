#include "../common.hpp"
struct Base{int g,c,d,v;bool dead;};
struct Fighter{int x,y,G,C,g=0,c=0;bool moved=false;};
static bool number(const string& s,long long& v){
    if(s.empty())return false;char* end=nullptr;errno=0;v=strtoll(s.c_str(),&end,10);return errno==0&&end==s.c_str()+s.size();
}
int main(int argc,char**argv){
    if(argc<4){answer(0);return 0;}Scan in(argv[1]);long long z;
    if(!in.integer(z)){answer(0);return 0;}int n=z;if(!in.integer(z)){answer(0);return 0;}int m=z;
    vector<string> grid(n);for(auto& row:grid)if(!in.tok(row,201)){answer(0);return 0;}
    vector<Base> blue,red;vector<int> bid(n*m,-1),rid(n*m,-1);
    for(int side=0;side<2;side++){
        if(!in.integer(z)){answer(0);return 0;}int cnt=z;
        for(int i=0;i<cnt;i++){
            long long x,y,g,c,d,v;
            if(!in.integer(x)||!in.integer(y)||!in.integer(g)||!in.integer(c)||!in.integer(d)||!in.integer(v)){answer(0);return 0;}
            Base b={(int)g,(int)c,(int)d,(int)v,d==0};
            if(side==0){bid[x*m+y]=blue.size();blue.push_back(b);}else{rid[x*m+y]=red.size();red.push_back(b);}
        }
    }
    if(!in.integer(z)){answer(0);return 0;}int k=z;
    vector<Fighter> fs(k);
    for(auto& f:fs){long long x,y,G,C;if(!in.integer(x)||!in.integer(y)||!in.integer(G)||!in.integer(C)){answer(0);return 0;}f.x=x;f.y=y;f.G=G;f.C=C;}
    long long W=0,V=0;for(auto& b:red){W+=b.v;if(b.dead)V+=b.v;}
    ifstream output(argv[2],ios::binary);if(!output){answer(0);return 0;}
    output.seekg(0,ios::end);auto bytes=output.tellg();if(bytes>80'000'000){answer(0);return 0;}output.seekg(0);
    string line;int frames=0;const int dx[4]={-1,1,0,0},dy[4]={0,0,-1,1};
    while(getline(output,line)){
        if(line.size()>1'000'000){answer(0);return 0;}
        if(!line.empty()&&line.back()=='\r')line.pop_back();
        istringstream ss(line);vector<string> a;string t;
        while(ss>>t){a.push_back(t);if(a.size()>5)break;}
        if(a.empty())continue;
        if(frames>=15000){answer(0);return 0;}
        if(a.size()==1&&a[0]=="OK"){
            frames++;for(auto& f:fs)f.moved=false;continue;
        }
        string cmd=a[0];int needed=(cmd=="move"?3:(cmd=="attack"?4:((cmd=="fuel"||cmd=="missile")?3:0)));
        if(!needed||(int)a.size()!=needed)continue;
        long long id,p,q=0;if(!number(a[1],id)||!number(a[2],p)||id<0||id>=k)continue;
        if(needed==4&&!number(a[3],q))continue;
        Fighter& f=fs[id];
        if(cmd=="move"){
            if(p<0||p>3||f.moved||f.g<=0)continue;
            int x=f.x+dx[p],y=f.y+dy[p];
            if(x<0||x>=n||y<0||y>=m)continue;
            int j=rid[x*m+y];if(j>=0&&!red[j].dead)continue;
            f.x=x;f.y=y;f.g--;f.moved=true;
        }else if(cmd=="fuel"||cmd=="missile"){
            int j=bid[f.x*m+f.y];if(j<0||p<=0)continue;
            Base& b=blue[j];
            if(cmd=="fuel"){
                if(p>b.g||p>f.G-f.g)continue;b.g-=p;f.g+=p;
            }else{
                if(p>b.c||p>f.C-f.c)continue;b.c-=p;f.c+=p;
            }
        }else{
            if(p<0||p>3||q<=0||q>f.c)continue;
            int x=f.x+dx[p],y=f.y+dy[p];if(x<0||x>=n||y<0||y>=m)continue;
            int j=rid[x*m+y];if(j<0||red[j].dead)continue;
            f.c-=q;Base& b=red[j];b.d-=q;if(b.d<=0){b.dead=true;V+=b.v;}
        }
    }
    if(W<=0){answer(0);return 0;}
    double low=100.0*V/W;
    answer(low<=60?max(0.0,low):min(100.0,60+log(V/(0.6*W))));
}
