#include "../common.hpp"
static constexpr int E=312,V=169;
static vector<int> vertexEdges[V],cellEdges[144];
static int eu[E],ev[E],ec1[E],ec2[E],clue[144];
static int found=0;static bool timed=false;static long long nodes=0;static chrono::steady_clock::time_point start;
static int parent[V];
static int root(int x){while(x!=parent[x]){parent[x]=parent[parent[x]];x=parent[x];}return x;}
static bool propagate(array<int8_t,E>& a){
    bool changed=true;
    while(changed){
        changed=false;
        for(int v=0;v<V;v++){
            int one=0,unknown=0;for(int e:vertexEdges[v]){one+=a[e]==1;unknown+=a[e]<0;}
            if(one>2 || (one==1&&unknown==0))return false;
            if(one==2 || (one==0&&unknown==1) || (one==1&&unknown==1)){
                int force=(one==1&&unknown==1)?1:0;
                for(int e:vertexEdges[v])if(a[e]<0){a[e]=force;changed=true;}
            }
        }
        for(int c=0;c<144;c++)if(clue[c]>=0){
            int one=0,unknown=0;for(int e:cellEdges[c]){one+=a[e]==1;unknown+=a[e]<0;}
            if(one>clue[c]||one+unknown<clue[c])return false;
            if(one==clue[c]||one+unknown==clue[c]){
                int force=one==clue[c]?0:1;
                for(int e:cellEdges[c])if(a[e]<0){a[e]=force;changed=true;}
            }
        }
    }
    iota(parent,parent+V,0);bool closed=false;int selected=0;
    for(int e=0;e<E;e++)if(a[e]==1){selected++;int u=root(eu[e]),v=root(ev[e]);if(u==v)closed=true;else parent[u]=v;}
    if(closed){
        int rr=-1;for(int e=0;e<E;e++)if(a[e]==1){int r=root(eu[e]);if(rr<0)rr=r;else if(rr!=r)return false;}
        for(int e=0;e<E;e++)if(a[e]<0)a[e]=0;
        for(int c=0;c<144;c++)if(clue[c]>=0){int one=0;for(int e:cellEdges[c])one+=a[e]==1;if(one!=clue[c])return false;}
        for(int v=0;v<V;v++){int one=0;for(int e:vertexEdges[v])one+=a[e]==1;if(one!=0&&one!=2)return false;}
        if(selected){found++;}return false;
    }
    return true;
}
static void dfs(array<int8_t,E> a){
    if(found>=6||timed)return;
    if((++nodes&1023)==0 && chrono::duration<double>(chrono::steady_clock::now()-start).count()>8.0){timed=true;return;}
    if(!propagate(a))return;
    int best=-1;double bestScore=-1;
    for(int e=0;e<E;e++)if(a[e]<0){
        double score=0;
        for(int c:{ec1[e],ec2[e]})if(c>=0&&clue[c]>=0){int u=0,one=0;for(int ee:cellEdges[c]){u+=a[ee]<0;one+=a[ee]==1;}score+=12.0/u+2.0*abs(clue[c]-one-0.5*u);}
        for(int v:{eu[e],ev[e]}){int u=0,one=0;for(int ee:vertexEdges[v]){u+=a[ee]<0;one+=a[ee]==1;}score+=3.0/u+(one?1:0);}
        if(score>bestScore){bestScore=score;best=e;}
    }
    if(best<0)return;
    auto b=a;b[best]=1;dfs(b);
    if(found>=6||timed)return;
    a[best]=0;dfs(a);
}
int main(int argc,char**argv){
    if(argc<4||tooLarge(argv[2],1'000'000)){answer(0);return 0;}Scan in(argv[1]);long long mode;if(!in.integer(mode)){answer(0);return 0;}
    const vector<string> templ={"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ","? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????","? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
    ifstream f(argv[2],ios::binary);if(!f){answer(0);return 0;}
    string row;int ones=0;fill(clue,clue+144,-1);
    for(int r=0;r<12;r++){
        if(!getline(f,row)||row.size()>1000){answer(0);return 0;}
        while(!row.empty()&&row.back()!=' '&&(row.back()<'0'||row.back()>'3'))row.pop_back();
        while(!row.empty()&&row.front()!=' '&&(row.front()<'0'||row.front()>'3'))row.erase(row.begin());
        if(row.size()!=12){answer(0);return 0;}
        for(int c=0;c<12;c++){
            char t=templ[r][c],x=row[c];
            if(t==' '){if(x!=' '){answer(0);return 0;}}
            else {if(x<'0'||x>'3'||(mode==1&&x=='0')){answer(0);return 0;}clue[12*r+c]=x-'0';ones+=x=='1';}
        }
    }
    while(getline(f,row)){if(!row.empty()&&row!="\r"){answer(0);return 0;}}
    auto H=[](int r,int c){return 12*r+c;};
    auto T=[](int r,int c){return 156+13*r+c;};
    for(int r=0;r<13;r++)for(int c=0;c<12;c++){int e=H(r,c),u=13*r+c,v=u+1;eu[e]=u;ev[e]=v;vertexEdges[u].push_back(e);vertexEdges[v].push_back(e);ec1[e]=r>0?12*(r-1)+c:-1;ec2[e]=r<12?12*r+c:-1;}
    for(int r=0;r<12;r++)for(int c=0;c<13;c++){int e=T(r,c),u=13*r+c,v=u+13;eu[e]=u;ev[e]=v;vertexEdges[u].push_back(e);vertexEdges[v].push_back(e);ec1[e]=c>0?12*r+c-1:-1;ec2[e]=c<12?12*r+c:-1;}
    for(int r=0;r<12;r++)for(int c=0;c<12;c++)cellEdges[12*r+c]={H(r,c),H(r+1,c),T(r,c),T(r,c+1)};
    array<int8_t,E> a;a.fill(-1);start=chrono::steady_clock::now();dfs(a);
    int c=found;double u=ones/56.0,L=0;
    if(c>=6)L=1+9*u;else if(c==5)L=10+10*u;else if(c==4)L=20+10*u;else if(c==3)L=30+10*u;else if(c==2)L=40+10*u;else if(c==1)L=50+50*u;
    if(timed&&c<6){answer(0);return 0;}
    if(c==1&&L>60){double deficit=56-ones;L=deficit==0?100:min(100.0,60+log(44.8/deficit));}
    answer(L);
}
