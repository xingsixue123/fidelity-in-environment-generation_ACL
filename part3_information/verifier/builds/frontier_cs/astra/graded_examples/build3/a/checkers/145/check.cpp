#include "common.h"
struct Constraint{vector<int> edges;int target;};
struct Solver{
    static constexpr int E=312,V=169;
    vector<Constraint> cs;
    array<vector<int>,E> incident;
    array<pair<int,int>,E> ends;
    array<int,E> val;
    vector<int> trail;
    int solutions=0;unsigned long long nodes=0;Budget budget;
    Solver(){val.fill(-1);for(int r=0;r<13;r++)for(int c=0;c<12;c++)ends[r*12+c]={r*13+c,r*13+c+1};for(int r=0;r<12;r++)for(int c=0;c<13;c++)ends[156+r*13+c]={r*13+c,(r+1)*13+c};for(int v=0;v<V;v++){vector<int>e;for(int i=0;i<E;i++)if(ends[i].first==v||ends[i].second==v)e.push_back(i);add(e,-1);}}
    void add(vector<int>e,int target){int id=cs.size();cs.push_back({e,target});for(int x:e)incident[x].push_back(id);}
    bool assign(int e,int x,vector<int>&q){if(val[e]>=0)return val[e]==x;val[e]=x;trail.push_back(e);for(int c:incident[e])q.push_back(c);return true;}
    void undo(size_t size){while(trail.size()>size){val[trail.back()]=-1;trail.pop_back();}}
    bool propagate(vector<int> q){
        for(;;){for(size_t head=0;head<q.size();head++){auto &c=cs[q[head]];int yes=0,unknown=0;for(int e:c.edges){yes+=val[e]==1;unknown+=val[e]<0;}int force=-1;if(c.target>=0){if(yes>c.target||yes+unknown<c.target)return false;if(yes==c.target)force=0;else if(yes+unknown==c.target)force=1;}else{if(yes>2||(yes==1&&unknown==0))return false;if(yes==2||(yes==0&&unknown==1))force=0;else if(yes==1&&unknown==1)force=1;}if(force>=0)for(int e:c.edges)if(val[e]<0&&!assign(e,force,q))return false;}q.clear();
            DSU d(V);int cycle=-1;for(int e=0;e<E;e++)if(val[e]==1){auto[a,b]=ends[e];if(!d.join(a,b))cycle=a;}
            if(cycle<0)return true;
            int rt=d.root(cycle);for(int e=0;e<E;e++)if(val[e]==1&&d.root(ends[e].first)!=rt)return false;
            for(int e=0;e<E;e++)if(val[e]<0)assign(e,0,q);
            if(q.empty())return true;
        }
    }
    void dfs(vector<int>q){if(solutions>=6)return;if((++nodes&4095)==0)need(budget.available());size_t old=trail.size();if(!propagate(move(q))){undo(old);return;}int edge=-1;double best=-1;for(size_t i=0;i<cs.size();i++){auto&c=cs[i];int yes=0,unknown=0;for(int e:c.edges){yes+=val[e]==1;unknown+=val[e]<0;}if(!unknown)continue;double priority=(c.target>=0?6.0:2.0)/unknown+(yes?1.0:0.0);for(int e:c.edges)if(val[e]<0){double score=priority+0.05*incident[e].size();if(score>best){best=score;edge=e;}}}if(edge<0){bool nonempty=false;for(int x:val)nonempty|=x==1;if(nonempty){DSU d(V);int root=-1;bool connected=true;for(int e=0;e<E;e++)if(val[e]==1)d.join(ends[e].first,ends[e].second);for(int e=0;e<E;e++)if(val[e]==1){int rt=d.root(ends[e].first);if(root<0)root=rt;else if(rt!=root)connected=false;}if(connected)solutions++;}}else{size_t mark=trail.size();for(int x:{1,0}){vector<int>next;assign(edge,x,next);dfs(move(next));undo(mark);if(solutions>=6)break;}}undo(old);}
};
int main(int argc,char**argv){return finish([&](){need(argc==4);Reader in(argv[1]),out(argv[2],1024);int mode=in.integer(0,1);vector<string>mask={"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ","? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????","? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};Solver solver;int ones=0;for(int r=0;r<12;r++){string s;need(out.line(s,12)&&s.size()==12);for(int c=0;c<12;c++){if(mask[r][c]==' '){need(s[c]==' ');continue;}need(s[c]>='0'+mode&&s[c]<='3');ones+=s[c]=='1';solver.add({r*12+c,(r+1)*12+c,156+r*13+c,156+r*13+c+1},s[c]-'0');}}need(out.get()==EOF);vector<int>q(solver.cs.size());iota(q.begin(),q.end(),0);solver.dfs(q);int count=solver.solutions;double u=ones/56.0;if(count==0)return 0.0;if(count>=6)return 1+9*u;if(count>=2)return 60-10*count+10*u;double low=50+50*u;return minimize_score(56-ones,44.8,low);});}
