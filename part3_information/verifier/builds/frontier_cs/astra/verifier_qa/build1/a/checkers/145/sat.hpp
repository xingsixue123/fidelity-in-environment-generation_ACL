#pragma once
// Small incremental CDCL solver. Literals are signed, one-based variable IDs.
class SAT {
    vector<vector<int>> clauses,watch;
    vector<int> value,level,reason,trail,limits,phase;
    vector<double> activity;
    int head=0;double increment=1;bool consistent=true;
    clock_t started;uint64_t ticks=0,literals=0;
    static int var(int lit){return abs(lit)-1;}
    static int index(int lit){return 2*var(lit)+(lit<0);}
    int truth(int lit)const{int v=value[var(lit)];return v<0?-1:(lit>0?v:1-v);}
    bool enqueue(int lit,int why){int v=var(lit),x=lit>0;if(value[v]>=0)return value[v]==x;value[v]=phase[v]=x;level[v]=limits.size();reason[v]=why;trail.push_back(lit);return true;}
    int attach(vector<int> c){
        literals+=c.size();
        if(clauses.size()>=500000 || literals>8000000){cerr<<"Loop solver exceeded its clause storage budget; conservative zero.\n";throw Invalid();}
        int id=clauses.size();clauses.push_back(move(c));if(clauses[id].size()>=2){watch[index(clauses[id][0])].push_back(id);watch[index(clauses[id][1])].push_back(id);}return id;
    }
    void budget(){if((++ticks&2047)==0 && double(clock()-started)/CLOCKS_PER_SEC>8.0){cerr<<"Loop solution count exceeded the 8-second CPU budget; conservative zero.\n";throw Invalid();}}
    int propagate(){
        while(head<int(trail.size())){budget();int falseLit=-trail[head++];auto &list=watch[index(falseLit)];
            for(size_t i=0;i<list.size();){int id=list[i];auto &c=clauses[id];if(c[0]==falseLit)swap(c[0],c[1]);
                if(truth(c[0])==1){++i;continue;}
                int replacement=-1;for(size_t k=2;k<c.size();++k)if(truth(c[k])!=0){replacement=k;break;}
                if(replacement>=0){swap(c[1],c[replacement]);watch[index(c[1])].push_back(id);list[i]=list.back();list.pop_back();continue;}
                if(truth(c[0])==0 || !enqueue(c[0],id))return id;
                ++i;
            }
        }return -1;
    }
    void cancel(int target){if(int(limits.size())<=target)return;int keep=limits[target];for(int i=trail.size()-1;i>=keep;--i){int v=var(trail[i]);value[v]=-1;reason[v]=-1;}trail.resize(keep);limits.resize(target);head=min(head,keep);}
    void bump(int v){activity[v]+=increment;if(activity[v]>1e100){for(double &x:activity)x*=1e-100;increment*=1e-100;}}
    pair<vector<int>,int> analyze(int conflict){
        vector<char> seen(value.size());vector<int> learned(1);int pending=0,p=0,at=trail.size()-1;
        do{const auto &c=clauses[conflict];for(int lit:c){int v=var(lit);if(p && v==var(p))continue;if(!seen[v]&&level[v]>0){seen[v]=true;bump(v);if(level[v]==int(limits.size()))++pending;else learned.push_back(lit);}}
            while(at>=0&&!seen[var(trail[at])])--at;
            require(at>=0);p=trail[at--];seen[var(p)]=false;--pending;conflict=reason[var(p)];
        }while(pending>0);
        learned[0]=-p;int back=0,slot=1;for(size_t i=1;i<learned.size();++i)if(level[var(learned[i])]>back){back=level[var(learned[i])];slot=i;}
        if(learned.size()>1)swap(learned[1],learned[slot]);
        increment/=0.95;return {move(learned),back};
    }
public:
    explicit SAT(int n,clock_t start):watch(2*n),value(n,-1),level(n),reason(n,-1),phase(n,0),activity(n),started(start){}
    void add(vector<int> c){
        cancel(0);if(!consistent)return;vector<int> reduced;
        for(int lit:c){if(truth(lit)==1)return;if(truth(lit)!=0)reduced.push_back(lit);activity[var(lit)]+=0.001;}
        if(reduced.empty()){consistent=false;return;}
        int id=attach(move(reduced));if(clauses[id].size()==1&&!enqueue(clauses[id][0],id))consistent=false;
    }
    bool solve(){
        if(!consistent)return false;
        int conflicts=0,restart=100;
        while(true){budget();int bad=propagate();if(bad>=0){if(limits.empty()){consistent=false;return false;}auto [learned,back]=analyze(bad);cancel(back);int lit=learned[0],id=attach(move(learned));require(enqueue(lit,id));
                if(++conflicts>=restart){cancel(0);conflicts=0;restart=min(10000,restart+restart/2);}
            }else{int next=-1;for(int v=0;v<int(value.size());++v)if(value[v]<0&&(next<0||activity[v]>activity[next]))next=v;
                if(next<0)return true;
                limits.push_back(trail.size());enqueue(phase[next]?next+1:-next-1,-1);}
        }
    }
    vector<int> model()const{return value;}
};
