#include <bits/stdc++.h>
using namespace std;
using Key=uint64_t;
static const string templ[12]={
    "?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ",
    "? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????",
    "? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "
};
struct Hash{size_t operator()(Key x)const{x^=x>>33;x*=0xff51afd7ed558ccdULL;x^=x>>33;return x;}};
static int bits(Key x,int at,int n){return int((x>>at)&((Key(1)<<n)-1));}
static Key put(Key x,int at,int n,int v){return (x&~(((Key(1)<<n)-1)<<at))|(Key(v)<<at);}
static Key canonical(Key x){
    int mp[8]={},next=1,left=bits(x,0,3);if(left){mp[left]=1;next=2;x=put(x,0,3,1);}
    for(int c=0;c<13;c++){int v=bits(x,3+3*c,3);if(v){if(!mp[v])mp[v]=next++;x=put(x,3+3*c,3,mp[v]);}}
    return x;
}
struct Solver{
    int clue[12][12];
    unordered_map<Key,unsigned char,Hash>cur,nxt;
    struct SearchState{array<unsigned char,312>edge;bool terminal=false;};
    int found=0,nodes=0,nodeLimit=120000;bool aborted=false;
    vector<int> cellEdges(int r,int c){return {r*12+c,(r+1)*12+c,156+r*13+c,156+r*13+c+1};}
    vector<int> vertexEdges(int r,int c){vector<int>v;if(r)v.push_back(156+(r-1)*13+c);if(r<12)v.push_back(156+r*13+c);if(c)v.push_back(r*12+c-1);if(c<12)v.push_back(r*12+c);return v;}
    pair<int,int> endpoints(int id){if(id<156){int r=id/12,c=id%12;return {r*13+c,r*13+c+1};}id-=156;int r=id/13,c=id%13;return {r*13+c,(r+1)*13+c};}
    bool assign(SearchState&s,int id,int value){
        if(s.edge[id]!=2)return s.edge[id]==value;
        if(value){auto [a,b]=endpoints(id);int dsu[169];iota(dsu,dsu+169,0);function<int(int)>get=[&](int x){return dsu[x]==x?x:dsu[x]=get(dsu[x]);};for(int j=0;j<312;j++)if(s.edge[j]==1){auto [u,v]=endpoints(j);dsu[get(u)]=get(v);}bool closes=get(a)==get(b);s.edge[id]=1;if(closes){for(auto &x:s.edge)if(x==2)x=0;s.terminal=true;}return true;
        }s.edge[id]=0;return true;
    }
    bool complete(SearchState&s){
        for(int r=0;r<13;r++)for(int c=0;c<13;c++){int d=0;for(int id:vertexEdges(r,c))d+=s.edge[id]==1;if(d!=0&&d!=2)return false;}
        for(int r=0;r<12;r++)for(int c=0;c<12;c++)if(clue[r][c]>=0){int d=0;for(int id:cellEdges(r,c))d+=s.edge[id]==1;if(d!=clue[r][c])return false;}
        int dsu[169];iota(dsu,dsu+169,0);int start=-1,selected=0;function<int(int)>get=[&](int x){return dsu[x]==x?x:dsu[x]=get(dsu[x]);};
        for(int id=0;id<312;id++)if(s.edge[id]==1){auto[a,b]=endpoints(id);dsu[get(a)]=get(b);start=a;selected++;}if(start<0)return false;
        for(int id=0;id<312;id++)if(s.edge[id]==1){auto[a,b]=endpoints(id);if(get(a)!=get(start))return false;}return selected>0;
    }
    bool propagate(SearchState&s){
        bool changed=true;while(changed&&!s.terminal){changed=false;
            for(int r=0;r<13;r++)for(int c=0;c<13;c++){auto es=vertexEdges(r,c);int one=0,unknown=0;for(int id:es){one+=s.edge[id]==1;unknown+=s.edge[id]==2;}if(one>2||(one==1&&!unknown)||(one==0&&unknown==1&&false))return false;
                if(one==2||((one==1||one==0)&&unknown==1))for(int id:es)if(s.edge[id]==2){int val=one==1?1:0;if(!assign(s,id,val))return false;changed=true;if(s.terminal)break;}
            }
            for(int r=0;r<12;r++)for(int c=0;c<12;c++)if(clue[r][c]>=0){auto es=cellEdges(r,c);int one=0,unknown=0;for(int id:es){one+=s.edge[id]==1;unknown+=s.edge[id]==2;}if(one>clue[r][c]||one+unknown<clue[r][c])return false;
                if(one==clue[r][c]||one+unknown==clue[r][c])for(int id:es)if(s.edge[id]==2){int val=one==clue[r][c]?0:1;if(!assign(s,id,val))return false;changed=true;if(s.terminal)break;}
            }
        }
        if(s.terminal||none_of(s.edge.begin(),s.edge.end(),[](int x){return x==2;})){if(complete(s)){found++;}return false;}return true;
    }
    void search(SearchState&s){
        if(found>=6||aborted)return;if(++nodes>nodeLimit){aborted=true;return;}if(!propagate(s)||found>=6)return;
        int pick=-1,best=999;
        for(int r=0;r<12;r++)for(int c=0;c<12;c++)if(clue[r][c]>=0){auto es=cellEdges(r,c);int un=0;for(int id:es)un+=s.edge[id]==2;if(un&&un<best){best=un;pick=es[0];for(int id:es)if(s.edge[id]==2){pick=id;break;}}}
        if(pick<0)for(int r=0;r<13;r++)for(int c=0;c<13;c++){auto es=vertexEdges(r,c);int one=0,un=0;for(int id:es){one+=s.edge[id]==1;un+=s.edge[id]==2;}if(one==1&&un){for(int id:es)if(s.edge[id]==2)pick=id;}}
        if(pick<0)for(int id=0;id<312;id++)if(s.edge[id]==2){pick=id;break;}if(pick<0)return;
        for(int val=1;val>=0;val--){SearchState t=s;if(assign(t,pick,val))search(t);if(found>=6||aborted)return;}
    }
    int quick(){SearchState s;s.edge.fill(2);search(s);return found;}
    void add(Key key,int ways){auto [it,ok]=nxt.emplace(key,0);if(it->second<6)it->second=min(6,it->second+ways);}
    int run(){
        cur.reserve(200000);nxt.reserve(200000);cur[0]=1;
        int finished=0;
        for(int r=0;r<13;r++)for(int c=0;c<13;c++){
            nxt.clear();
            for(auto &[key,ways]:cur){
                int left=bits(key,0,3),up=bits(key,3+3*c,3),hp=bits(key,42,12);bool prevUp=bits(key,54,1),closed=bits(key,55,1);
                for(int right=0;right<=1;right++)for(int down=0;down<=1;down++){
                    if((c==12&&right)||(r==12&&down))continue;
                    int degree=!!left+!!up+right+down;if(degree!=0&&degree!=2)continue;if(closed&&degree)continue;
                    if(r&&c&&clue[r-1][c-1]>=0){int total=(hp&1)+!!left+prevUp+!!up;if(total!=clue[r-1][c-1])continue;}
                    Key z=key;z=put(z,0,3,0);z=put(z,3+3*c,3,0);bool nc=closed;
                    if(left&&up){
                        if(left==up){
                            bool other=false;for(int j=0;j<13;j++)if(j!=c&&bits(z,3+3*j,3))other=true;if(other)continue;nc=true;
                        }else{
                            for(int j=0;j<13;j++)if(bits(z,3+3*j,3)==up)z=put(z,3+3*j,3,left);
                        }
                    }else if(left){
                        if(right)z=put(z,0,3,left);if(down)z=put(z,3+3*c,3,left);
                    }else if(up){
                        if(right)z=put(z,0,3,up);if(down)z=put(z,3+3*c,3,up);
                    }else if(right&&down){
                        z=put(z,0,3,7);z=put(z,3+3*c,3,7);
                    }
                    int nextHp=hp;if(c){nextHp=(nextHp>>1)|(!!left<<11);}z=put(z,42,12,nextHp);z=put(z,54,1,!!up);z=put(z,55,1,nc);
                    if(nc&&!closed){
                        bool noMore=true;for(int rr=0;rr<12&&noMore;rr++)for(int cc=0;cc<12;cc++){bool future=rr+1>r||(rr+1==r&&cc+1>c);if(future&&clue[rr][cc]>0){noMore=false;break;}}
                        if(noMore){finished=min(6,finished+ways);continue;}
                    }
                    add(canonical(z),ways);
                }
            }
            cur.swap(nxt);
        }
        int answer=finished;for(auto &[key,ways]:cur)if(bits(key,55,1))answer=min(6,answer+ways);return answer;
    }
};
int main(int argc,char**argv){
    if(argc<3){cout<<"POINTS 0\n";return 0;}ifstream in(argv[1]);int task;in>>task;ifstream out(argv[2],ios::binary);out.seekg(0,ios::end);if(out.tellg()>1000000){cout<<"POINTS 0\n";return 0;}out.seekg(0);
    string lines[12];for(int r=0;r<12;r++){if(!getline(out,lines[r])){cout<<"POINTS 0\n";return 0;}if(!lines[r].empty()&&lines[r].back()=='\r')lines[r].pop_back();if(lines[r].size()!=12){cout<<"POINTS 0\n";return 0;}}
    string extra;if(getline(out,extra)){cout<<"POINTS 0\n";return 0;}Solver solver;int ones=0;
    for(int r=0;r<12;r++)for(int c=0;c<12;c++){
        if(templ[r][c]==' '){if(lines[r][c]!=' '){cout<<"POINTS 0\n";return 0;}solver.clue[r][c]=-1;}
        else{char d=lines[r][c];if(d<'0'||d>'3'||(task==1&&d=='0')){cout<<"POINTS 0\n";return 0;}solver.clue[r][c]=d-'0';ones+=d=='1';}
    }
    int count=solver.quick();if(solver.aborted&&count<6)count=solver.run();double u=ones/56.0,L;if(count==0)L=0;else if(count>=6)L=1+9*u;else if(count==5)L=10+10*u;else if(count==4)L=20+10*u;else if(count==3)L=30+10*u;else if(count==2)L=40+10*u;else{L=50+50*u;int E=56-ones;if(E==0)L=100;else if(L>60)L=min(100.0,60+log(44.8/E));}
    cout<<setprecision(12)<<"POINTS "<<L<<"\n";
}
