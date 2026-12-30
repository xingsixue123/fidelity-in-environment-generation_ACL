#include <bits/stdc++.h>
using namespace std;

struct State {
    array<unsigned char,13> label{};
    unsigned short horizontal=0,vertical=0;
    bool operator<(const State&other)const{
        if(horizontal!=other.horizontal)return horizontal<other.horizontal;
        if(vertical!=other.vertical)return vertical<other.vertical;
        return label<other.label;
    }
};
struct DSU {
    array<int,26> parent;
    DSU(){parent.fill(-1);}
    int find(int x){while(parent[x]>=0){if(parent[parent[x]]>=0)parent[x]=parent[parent[x]];x=parent[x];}return x;}
    bool join(int a,int b){a=find(a);b=find(b);if(a==b)return false;if(parent[a]>parent[b])swap(a,b);parent[a]+=parent[b];parent[b]=a;return true;}
};
struct Solver {
    vector<string>grid;
    bool aborted=false;
    map<State,int>memo[12];
    long long nodes=0;
    chrono::steady_clock::time_point deadline=chrono::steady_clock::now()+chrono::seconds(8);
    Solver(const vector<string>&g):grid(g){}
    State initial(int horizontal){
        State state;state.horizontal=horizontal;DSU dsu;
        for(int c=0;c<12;++c)if(horizontal>>c&1)dsu.join(c,c+1);
        array<int,13>roots;roots.fill(-1);int next=1;
        for(int c=0;c<13;++c){bool active=(c<12&&(horizontal>>c&1))||(c>0&&(horizontal>>(c-1)&1));if(active){int root=dsu.find(c);if(roots[root]<0)roots[root]=next++;state.label[c]=roots[root];}}
        return state;
    }
    int dfs(int row,const State&state,array<int,12>histH={},array<int,12>histV={}){
        if(aborted)return 0;if(++nodes%4096==0&&chrono::steady_clock::now()>deadline){aborted=true;return 0;}
        if(row==12)return 0;
        auto cached=memo[row].find(state);if(cached!=memo[row].end())return cached->second;
        int answer=0;
        {
                int vertical=0;bool valid=true;
                for(int c=0;c<13;++c){int degree=state.vertical>>c&1;if(c<12)degree+=state.horizontal>>c&1;if(c)degree+=state.horizontal>>(c-1)&1;
                    if(degree==1)vertical|=1<<c;else if(degree!=0&&degree!=2){valid=false;break;}
                }
                    if(!valid){memo[row][state]=0;return 0;}histH[row]=state.horizontal;histV[row]=vertical;
                int fixed=0,free=0;
                for(int c=0;c<12;++c)if(isdigit(grid[row][c])){int remainder=grid[row][c]-'0'-((state.horizontal>>c)&1)-((vertical>>c)&1)-((vertical>>(c+1))&1);if(remainder<0||remainder>1){valid=false;break;}if(remainder)fixed|=1<<c;}else free|=1<<c;
                if(!valid){memo[row][state]=0;return 0;}
                int mask=free;
                while(true){int bottom=fixed|mask;bool bottom_valid=true;for(int c=0;c<13;++c){int degree=(vertical>>c&1)+(c<12?(bottom>>c&1):0)+(c?(bottom>>(c-1)&1):0);if(degree>2)bottom_valid=false;}if(!bottom_valid){if(mask==0)break;mask=(mask-1)&free;continue;}DSU dsu;
                    for(int c=0;c<13;++c)for(int d=c+1;d<13;++d)if(state.label[c]&&state.label[c]==state.label[d])dsu.join(c,d);
                    int cycles=0,cycle_root=-1;
                    auto add_edge=[&](int a,int b){if(!dsu.join(a,b)){++cycles;cycle_root=dsu.find(a);}};
                    for(int c=0;c<13;++c)if(vertical>>c&1)add_edge(c,13+c);
                    for(int c=0;c<12;++c)if(bottom>>c&1)add_edge(13+c,14+c);
                    if(cycles){bool one=cycles==1;
                        for(int c=0;c<13;++c)if(state.label[c]&&dsu.find(c)!=cycle_root)one=false;
                        for(int c=0;c<13;++c)if(vertical>>c&1&&dsu.find(13+c)!=cycle_root)one=false;
                        for(int c=0;c<12;++c)if(bottom>>c&1&&dsu.find(13+c)!=cycle_root)one=false;
                        for(int c=0;c<13;++c){int degree=(vertical>>c&1)+(c<12?(bottom>>c&1):0)+(c?(bottom>>(c-1)&1):0);if(degree!=0&&degree!=2)one=false;}
                        for(int future=row+1;future<12;++future)for(char ch:grid[future])if(isdigit(ch)&&ch!='0')one=false;
                        if(one)answer=min(6,answer+1);
                    }else{
                        State following;following.horizontal=bottom;following.vertical=vertical;array<int,26>roots;roots.fill(-1);int label=1;
                        for(int c=0;c<13;++c){bool active=(vertical>>c&1)||(c<12&&(bottom>>c&1))||(c>0&&(bottom>>(c-1)&1));if(active){int root=dsu.find(13+c);if(roots[root]<0)roots[root]=label++;following.label[c]=roots[root];}}
                        answer=min(6,answer+dfs(row+1,following,histH,histV));
                    }
                    if(answer>=6||aborted)break;if(mask==0)break;mask=(mask-1)&free;
                }
        }
        memo[row][state]=answer;return answer;
    }
    int count(){
        int answer=0;for(int h=0;h<4096&&answer<6&&!aborted;++h)answer=min(6,answer+dfs(0,initial(h)));return answer;
    }
};
int main(int argc,char**argv){
    auto finish=[](double p){cout<<fixed<<setprecision(6)<<"POINTS "<<max(0.0,min(100.0,p))<<'\n';return 0;};
    if(argc<3)return finish(0);error_code output_error;auto output_size=filesystem::file_size(argv[2],output_error);if(!output_error&&output_size>1000)return finish(0);ifstream in(argv[1]);int type;if(!(in>>type)||(type!=0&&type!=1))return finish(0);
    ifstream out(argv[2],ios::binary);vector<string>g;string line;while(g.size()<12&&getline(out,line)){if(!line.empty()&&line.back()=='\r')line.pop_back();g.push_back(line);}if(g.size()!=12)return finish(0);string extra;if(getline(out,extra))return finish(0);
    const string templ[12]={"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ","? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????","? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
    int ones=0;
    for(int r=0;r<12;++r){if(g[r].size()!=12)return finish(0);for(int c=0;c<12;++c){if(templ[r][c]==' '){if(g[r][c]!=' ')return finish(0);}else{if(g[r][c]<'0'+type||g[r][c]>'3')return finish(0);ones+=g[r][c]=='1';}}}
    Solver solver(g);int count=solver.count();if(solver.aborted)return finish(0);double u=ones/56.0,L;
    if(count==0)L=0;else if(count>=6)L=1+9*u;else if(count==5)L=10+10*u;else if(count==4)L=20+10*u;else if(count==3)L=30+10*u;else if(count==2)L=40+10*u;else L=50+50*u;
    if(count!=1||L<=60)return finish(L);double deficit=56-ones;if(deficit==0)return finish(100);return finish(min(100.0,60.0+log(44.8/deficit)));
}
