#include "common.hpp"
// Exact constraint search, stopping after the sixth single-loop solution.
struct Constraint{vector<int>edges;int target,on=0,unknown=0;};
struct Undo{int e,ra,rb,size;bool closed;};
class LoopCounter {
    vector<Constraint>cs;vector<vector<int>>incident;vector<pair<int,int>>ends;
    vector<int>val,parent,sz;vector<Undo>trail;
    int selected=0,solutions=0;bool closed=false;uint64_t nodes=0;clock_t start;
    int root(int u){while(parent[u]!=u)u=parent[u];return u;}
    bool put(int e,int v,vector<int>&todo){
        if(val[e]>=0)return val[e]==v;
        Undo u{e,-1,-1,0,closed};val[e]=v;
        for(int c:incident[e]){--cs[c].unknown;cs[c].on+=v;todo.push_back(c);}
        bool ok=true;
        if(v){++selected;int a=root(ends[e].first),b=root(ends[e].second);
            if(closed)ok=false;
            else if(a==b){closed=true;ok=selected==sz[a];}
            else{if(sz[a]<sz[b])swap(a,b);u.ra=a;u.rb=b;u.size=sz[a];parent[b]=a;sz[a]+=sz[b];}
        }
        trail.push_back(u);return ok;
    }
    void undo(size_t mark){while(trail.size()>mark){auto u=trail.back();trail.pop_back();int v=val[u.e];
        for(int c:incident[u.e]){++cs[c].unknown;cs[c].on-=v;}selected-=v;val[u.e]=-1;closed=u.closed;
        if(u.ra>=0){parent[u.rb]=u.rb;sz[u.ra]=u.size;}
    }}
    bool propagate(vector<int>&todo){
        while(!todo.empty()){
            int id=todo.back();todo.pop_back();auto&c=cs[id];int forced=-1;
            if(c.target>=0){if(c.on>c.target||c.on+c.unknown<c.target)return false;if(c.on==c.target)forced=0;else if(c.on+c.unknown==c.target)forced=1;}
            else{if(c.on>2)return false;if(c.on==2)forced=0;else if(c.on==1){if(c.unknown==0)return false;if(c.unknown==1)forced=1;}else if(c.unknown==1)forced=0;}
            if(forced>=0)for(int e:c.edges)if(val[e]<0&&!put(e,forced,todo))return false;
        }
        return true;
    }
    vector<int> patterns(const Constraint&c,vector<int>&edges){
        edges.clear();for(int e:c.edges)if(val[e]<0)edges.push_back(e);vector<int>ans;
        for(int p=0;p<(1<<(int)edges.size());++p){int degree=c.on+__builtin_popcount((unsigned)p);if(c.target>=0?degree==c.target:(degree==0||degree==2))ans.push_back(p);}
        return ans;
    }
    void dfs(vector<int>todo){
        if(solutions>=6)return;
        if((++nodes&4095)==0&&double(clock()-start)/CLOCKS_PER_SEC>7.5)throw GraderError{"LOOP_SEARCH_LIMIT"};
        size_t mark=trail.size();if(!propagate(todo)){undo(mark);return;}
        if(closed){bool ok=true;for(auto&c:cs)if(c.target>=0&&c.on!=c.target)ok=false;if(ok)++solutions;undo(mark);return;}
        int best=-1,bestCount=100;double bestWeight=-1;vector<int>tmp;
        for(int i=0;i<(int)cs.size();++i)if(cs[i].unknown){auto opts=patterns(cs[i],tmp);if(opts.empty()){undo(mark);return;}
            double weight=0;for(int e:tmp)for(int j:incident[e])weight+=(cs[j].target>=0?2.0:1.0)/(cs[j].unknown+0.25);
            if((int)opts.size()<bestCount||((int)opts.size()==bestCount&&weight>bestWeight)){best=i;bestCount=opts.size();bestWeight=weight;}
        }
        if(best<0){undo(mark);return;}
        vector<int>edges;auto opts=patterns(cs[best],edges);
        // Try occupied patterns before an empty vertex to find six witnesses fast.
        stable_sort(opts.begin(),opts.end(),[](int a,int b){return __builtin_popcount((unsigned)a)>__builtin_popcount((unsigned)b);});
        for(int p:opts){size_t branch=trail.size();vector<int>next;bool ok=true;
            for(int i=0;i<(int)edges.size();++i)if(!put(edges[i],(p>>i)&1,next)){ok=false;break;}
            if(ok)dfs(move(next));
            undo(branch);if(solutions>=6)break;
        }
        undo(mark);
    }
public:
    LoopCounter(const vector<string>&grid){
        int H=grid.size(),W=grid[0].size();parent.resize((H+1)*(W+1));sz.assign(parent.size(),1);
        iota(parent.begin(),parent.end(),0);vector<vector<int>>h(H+1,vector<int>(W)),v(H,vector<int>(W+1));
        for(int r=0;r<H+1;++r)for(int c=0;c<W;++c){h[r][c]=ends.size();ends.emplace_back(r*(W+1)+c,r*(W+1)+c+1);}
        for(int r=0;r<H;++r)for(int c=0;c<W+1;++c){v[r][c]=ends.size();ends.emplace_back(r*(W+1)+c,(r+1)*(W+1)+c);}
        auto add=[&](vector<int>e,int target){cs.push_back({move(e),target,0,0});cs.back().unknown=cs.back().edges.size();};
        for(int r=0;r<H+1;++r)for(int c=0;c<W+1;++c){vector<int>e;if(c>0)e.push_back(h[r][c-1]);if(c<W)e.push_back(h[r][c]);if(r>0)e.push_back(v[r-1][c]);if(r<H)e.push_back(v[r][c]);add(e,-1);}
        for(int r=0;r<H;++r)for(int c=0;c<W;++c)if(grid[r][c]!=' ')add({h[r][c],h[r+1][c],v[r][c],v[r][c+1]},grid[r][c]-'0');
        incident.resize(ends.size());val.assign(ends.size(),-1);for(int i=0;i<(int)cs.size();++i)for(int e:cs[i].edges)incident[e].push_back(i);
    }
    int count(){start=clock();vector<int>todo(cs.size());iota(todo.begin(),todo.end(),0);dfs(move(todo));return solutions;}
};
static const vector<string> shape={
"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ",
"? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????",
"? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
int main(int argc,char**argv){return checkedMain(argc,argv,[](Reader&in,Reader&out,const char*){
    int mode=in.integer(0,1),ones=0;vector<string>grid(12);
    auto keep=[](char c){return c==' '||(c>='0'&&c<='3');};
    for(int r=0;r<12;++r){
        // Trim end decorations while streaming, without storing a giant line.
        need(out.peek()!=EOF);string row;bool started=false;size_t length=0,last=0;int ch;
        while((ch=out.get())!=EOF&&ch!='\n'){
            if(!started){if(!keep((char)ch))continue;started=true;}
            if(length<12)row+=(char)ch;
            ++length;
            if(keep((char)ch)){need(length<=12);last=length;}
        }
        need(last==12);grid[r]=row;
        for(int c=0;c<12;++c){char ch=grid[r][c];if(shape[r][c]==' ')need(ch==' ');else{need(ch>='0'+mode&&ch<='3');ones+=ch=='1';}}
    }
    string tail;while(out.line(tail,1))need(tail.empty());
    int count;try{count=LoopCounter(grid).count();}catch(const GraderError&e){if(e.message!="LOOP_SEARCH_LIMIT")throw;cerr<<"Loop search exceeded 7.5 CPU seconds; conservatively rejected\n";return 0.0;}
    double u=ones/56.0;
    if(count==0)return 0.0;
    if(count>=6)return 1+9*u;
    if(count>=2)return 60-10*count+10*u;
    return minimizing(56-ones,44.8,50+50*u);
});}
