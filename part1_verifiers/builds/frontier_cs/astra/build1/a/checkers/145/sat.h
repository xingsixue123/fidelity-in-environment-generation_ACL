#pragma once
// Small incremental CDCL solver. Clauses added between solves are permanent.
// No external SAT dependency; all deductions preserve exact satisfiability.
class SAT {
    struct Clause {vector<int> l;};
    int n;vector<Clause> cs;vector<vector<int>> watch;
    vector<int> val,lev,reason,trail,limits,phase;vector<double> activity;
    vector<unsigned char> seen;size_t head=0;double increment=1;bool consistent=true;
    clock_t started;unsigned long long ticks=0;size_t literals=0;
    int idx(int l)const{return 2*(abs(l)-1)+(l<0);}
    int value(int l)const{int x=val[abs(l)-1];return x<0?-1:(l>0?x:1-x);}
    void budget(){if((++ticks&1023)==0)require(double(clock()-started)/CLOCKS_PER_SEC<8.0);}
    bool enqueue(int l,int why){int v=abs(l)-1;if(val[v]>=0)return value(l)==1;
        val[v]=l>0;lev[v]=limits.size();reason[v]=why;phase[v]=val[v];trail.push_back(l);return true;}
    int attach(vector<int> c){literals+=c.size();require(cs.size()<300000&&literals<=8000000);int id=cs.size();cs.push_back({move(c)});
        if(cs[id].l.size()>1){watch[idx(cs[id].l[0])].push_back(id);watch[idx(cs[id].l[1])].push_back(id);}return id;}
    int propagate(){
        while(head<trail.size()){
            budget();int f=-trail[head++];auto& w=watch[idx(f)];size_t j=0;
            for(size_t i=0;i<w.size();i++){
                if((i&4095)==0)require(double(clock()-started)/CLOCKS_PER_SEC<8.0);
                int id=w[i];auto& c=cs[id].l;if(c[0]==f)swap(c[0],c[1]);require(c[1]==f);
                if(value(c[0])==1){w[j++]=id;continue;}
                size_t k=2;while(k<c.size()&&value(c[k])==0)++k;
                if(k<c.size()){swap(c[1],c[k]);watch[idx(c[1])].push_back(id);continue;}
                w[j++]=id;
                if(value(c[0])==0||!enqueue(c[0],id)){
                    for(++i;i<w.size();i++)w[j++]=w[i];w.resize(j);return id;
                }
            }
            w.resize(j);
        }
        return -1;
    }
    void bump(int v){activity[v]+=increment;if(activity[v]>1e100){for(auto& x:activity)x*=1e-100;increment*=1e-100;}}
    pair<vector<int>,int> analyze(int conflict){
        vector<int> learned(1),touched;int open=0,p=0;int ti=int(trail.size())-1;
        do {
            require(conflict>=0);
            for(int l:cs[conflict].l){int v=abs(l)-1;if(abs(l)==abs(p)||seen[v]||lev[v]==0)continue;
                seen[v]=1;touched.push_back(v);bump(v);if(lev[v]==int(limits.size()))++open;else learned.push_back(l);}
            while(ti>=0&&!seen[abs(trail[ti])-1])--ti;require(ti>=0);p=trail[ti--];
            seen[abs(p)-1]=0;--open;conflict=reason[abs(p)-1];
        }while(open>0);
        learned[0]=-p;int back=0,best=1;
        for(size_t i=1;i<learned.size();i++)if(lev[abs(learned[i])-1]>back){back=lev[abs(learned[i])-1];best=i;}
        if(learned.size()>1)swap(learned[1],learned[best]);for(int v:touched)seen[v]=0;
        return {move(learned),back};
    }
public:
    SAT(int variables):n(variables),watch(2*n),val(n,-1),lev(n),reason(n,-1),phase(n),activity(n),seen(n),started(clock()){}
    void cancel(int level=0){if(int(limits.size())<=level)return;size_t keep=limits[level];
        for(size_t i=keep;i<trail.size();i++){int v=abs(trail[i])-1;val[v]=-1;reason[v]=-1;}
        trail.resize(keep);limits.resize(level);head=min(head,keep);
    }
    void add(vector<int> c){
        cancel();if(!consistent)return;sort(c.begin(),c.end());c.erase(unique(c.begin(),c.end()),c.end());
        for(int l:c)if(binary_search(c.begin(),c.end(),-l)||value(l)==1)return;
        c.erase(remove_if(c.begin(),c.end(),[&](int l){return value(l)==0;}),c.end());
        if(c.empty()){consistent=false;return;}int id=attach(move(c));
        if(cs[id].l.size()==1&&!enqueue(cs[id].l[0],id))consistent=false;
    }
    bool solve(){
        cancel();if(!consistent)return false;int conflicts=0,restart=100;
        while(true){
            budget();int c=propagate();
            if(c>=0){
                if(limits.empty()){consistent=false;return false;}
                auto [learned,back]=analyze(c);cancel(back);int id=attach(move(learned));require(enqueue(cs[id].l[0],id));increment*=1.05;
                if(++conflicts>=restart){cancel();conflicts=0;restart=min(10000,restart+restart/2);}
            }else{
                int v=-1;for(int i=0;i<n;i++)if(val[i]<0&&(v<0||activity[i]>activity[v]))v=i;
                if(v<0)return true;limits.push_back(trail.size());enqueue(phase[v]?v+1:-v-1,-1);
            }
        }
    }
    bool selected(int v)const{return val[v-1]==1;}
};
