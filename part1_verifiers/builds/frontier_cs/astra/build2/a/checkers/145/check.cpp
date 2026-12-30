#include "common.hpp"
// Exact constraint search, stopping as soon as six distinct single loops are found.
struct Solver {
    struct Restart {};
    static constexpr int E=312,V=169;
    vector<vector<int>> ce,ec;vector<int>target;array<int,E>eu,ev,val;vector<int>ones,freec,trail;
    vector<int>parent,size;vector<array<int,3>>history;int count=0;uint64_t nodes=0,attempt_nodes=0,attempt_limit=UINT64_MAX;clock_t start=clock();
    set<array<uint64_t,5>>solutions;mt19937 rng{145};bool randomized=false;
    bool closed=false;
    Solver(){val.fill(-1);ce.resize(V);target.assign(V,-1);ec.resize(E);parent.resize(V);iota(parent.begin(),parent.end(),0);size.assign(V,1);
        int e=0;for(int r=0;r<=12;++r)for(int c=0;c<12;++c)add(e++,r*13+c,r*13+c+1);
        for(int r=0;r<12;++r)for(int c=0;c<=12;++c)add(e++,r*13+c,(r+1)*13+c);
    }
    void add(int e,int u,int v){eu[e]=u;ev[e]=v;ce[u].push_back(e);ce[v].push_back(e);ec[e]={u,v};}
    void clue(int r,int c,int d){int i=ce.size();target.push_back(d);ce.push_back({r*12+c,(r+1)*12+c,156+r*13+c,156+r*13+c+1});for(int e:ce.back())ec[e].push_back(i);}
    int root(int u){while(parent[u]!=u)u=parent[u];return u;}
    bool assign(int e,int x,vector<int>&queue){if(val[e]!=-1)return val[e]==x;if(x&&closed)return false;
        val[e]=x;trail.push_back(e);for(int c:ec[e]){freec[c]--;ones[c]+=x;queue.push_back(c);}
        if(x){int u=root(eu[e]),v=root(ev[e]);if(u==v){closed=true;for(int f:trail)if(val[f]==1&&root(eu[f])!=u)return false;
                for(int f=0;f<E;++f)if(val[f]==-1&&!assign(f,0,queue))return false;
            }else{if(size[u]<size[v])swap(u,v);history.push_back({v,u,size[u]});parent[v]=u;size[u]+=size[v];}}
        return true;
    }
    bool propagate(vector<int>&q){for(size_t p=0;p<q.size();++p){int c=q[p],a=ones[c],b=freec[c],want=target[c];int force=-1;
            if(want>=0){if(a>want||a+b<want)return false;if(a==want)force=0;else if(a+b==want)force=1;}
            else{if(a>2||(a==1&&b==0))return false;if(a==2||(a==0&&b==1))force=0;else if(a==1&&b==1)force=1;}
            if(force>=0)for(int e:ce[c])if(val[e]==-1&&!assign(e,force,q))return false;
        }return true;
    }
    bool global(vector<int>&q){
        // A single loop cannot use a bridge in the graph of still-possible
        // edges, or have selected edges in different possible components.
        int tin[V]={},low[V]={},component[V]={},timer=0,cc=0;
        vector<int>bridges;
        function<void(int,int)>dfs=[&](int u,int pe){
            tin[u]=low[u]=++timer;component[u]=cc;
            for(int e:ce[u])if(e!=pe && val[e]!=0){int v=eu[e]^ev[e]^u;
                if(tin[v])low[u]=min(low[u],tin[v]);
                else{dfs(v,e);low[u]=min(low[u],low[v]);if(low[v]>tin[u])bridges.push_back(e);}
            }
        };
        for(int u=0;u<V;++u)if(!tin[u]){++cc;dfs(u,-1);}
        int chosen=0;for(int e:trail)if(val[e]==1){int c=component[eu[e]];if(chosen&&chosen!=c)return false;chosen=c;}
        for(int e:bridges)if(!assign(e,0,q))return false;
        if(chosen)for(int e=0;e<E;++e)if(val[e]==-1&&component[eu[e]]!=chosen)if(!assign(e,0,q))return false;
        return true;
    }
    void undo(size_t t,size_t h,bool cl){while(trail.size()>t){int e=trail.back();trail.pop_back();for(int c:ec[e]){++freec[c];ones[c]-=val[e];}val[e]=-1;}while(history.size()>h){auto a=history.back();history.pop_back();parent[a[0]]=a[0];size[a[1]]=a[2];}closed=cl;}
    void dfs(vector<int>q){if(count>=6)return;if(++attempt_nodes>attempt_limit)throw Restart{};if((++nodes&1023)==0 && double(clock()-start)/CLOCKS_PER_SEC>8.0)throw Invalid{};
        while(true){if(!propagate(q))return;if(closed){array<uint64_t,5>bits{};for(int e:trail)if(val[e]==1)bits[e/64]|=1ULL<<(e%64);solutions.insert(bits);count=solutions.size();return;}q.clear();if(!global(q))return;if(q.empty())break;}
        // Select the tightest unfinished constraint, then its most constrained edge.
        int best=-1,rank=INT_MAX;for(int c=0;c<int(ce.size());++c)if(freec[c]){
            int choices=100;if(target[c]>=0){int need=target[c]-ones[c];choices=(freec[c]==4&&need==2)?6:freec[c];}
            else if(ones[c]==1)choices=freec[c];else choices=1+freec[c]*(freec[c]-1)/2;
            int score=choices*100+(target[c]>=0?0:20)+freec[c];if(score<rank||(randomized&&score==rank&&rng()%3==0)){rank=score;best=c;}}
        if(best<0)return;int edge=-1,strength=-1;for(int e:ce[best])if(val[e]==-1){int s=0;for(int c:ec[e])s+=(target[c]>=0?10:3)*(5-freec[c]);if(s>strength||(randomized&&s==strength&&rng()%2==0)){strength=s;edge=e;}}
        size_t t=trail.size(),h=history.size();bool cl=closed;
        int first=randomized?int(rng()%2):1;for(int x:{first,first^1}){vector<int>next;if(assign(edge,x,next))dfs(move(next));undo(t,h,cl);if(count>=6)return;}
    }
    int solve(){ones.assign(ce.size(),0);for(auto&v:ce)freec.push_back(v.size());
        for(int attempt=0;;++attempt){vector<int>q(ce.size());iota(q.begin(),q.end(),0);attempt_nodes=0;attempt_limit=4096ULL<<min(attempt/16,8);randomized=attempt>0;
            try{dfs(move(q));return count;}catch(Restart&){undo(0,0,false);}
        }
    }
};
int main(int argc,char**argv){return run_checker(argc,argv,[](char**a){
    Reader in(a[1]);int mode=in.integer(0,1);in.end();auto out=lines(read_file(a[2],1024));require(out.size()==12);
    const vector<string>pattern={"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ","? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????","? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
    Solver solver;int u=0;for(int r=0;r<12;++r){require(out[r].size()==12);for(int c=0;c<12;++c){char ch=out[r][c];if(pattern[r][c]==' ')require(ch==' ');else{require(ch>='0'+mode&&ch<='3');u+=ch=='1';solver.clue(r,c,ch-'0');}}}
    int count=solver.solve();long double fraction=u/56.L;if(count==0)return 0.L;if(count>=6)return 1+9*fraction;if(count>=2)return (60-10*count)+10*fraction;
    long double low=50+50*fraction;return minimize_score(56-u,44.8L,low);
});}
