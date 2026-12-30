#pragma once
// Small incremental CDCL SAT engine: two watched literals and first-UIP learning.
class SAT {
    vector<vector<int>>clauses,watches;
    vector<int>value,level,reason,trail,limits,phase;
    vector<double>activity;
    vector<char>seen;
    size_t head=0,stored=0;
    bool inconsistent=false;
    double increment=1;
    chrono::steady_clock::time_point start=chrono::steady_clock::now();
    int truth(int lit)const {return value[lit/2]<0?-1:value[lit/2]^(lit&1);}
    void enqueue(int lit,int why){int v=lit/2;value[v]=1^(lit&1);phase[v]=value[v];level[v]=limits.size();reason[v]=why;trail.push_back(lit);}
    int keep(vector<int>c){int id=clauses.size();stored+=c.size();need(stored<8000000&&id<400000);clauses.push_back(move(c));if(clauses[id].size()>1){watches[clauses[id][0]].push_back(id);watches[clauses[id][1]].push_back(id);}return id;}
    int propagate(){
        while(head<trail.size()){
            int false_lit=trail[head++]^1;auto&list=watches[false_lit];size_t write=0;
            for(size_t i=0;i<list.size();i++){
                int id=list[i];auto&c=clauses[id];if(c[0]==false_lit)swap(c[0],c[1]);
                if(truth(c[0])==1){list[write++]=id;continue;}
                int replacement=-1;for(int j=2;j<(int)c.size();j++)if(truth(c[j])!=0){replacement=j;break;}
                if(replacement>=0){swap(c[1],c[replacement]);watches[c[1]].push_back(id);continue;}
                list[write++]=id;
                if(truth(c[0])==0){while(++i<list.size())list[write++]=list[i];list.resize(write);return id;}
                enqueue(c[0],id);
            }list.resize(write);
        }return -1;
    }
    void cancel(int target){
        if((int)limits.size()<=target)return;
        int cut=limits[target];for(size_t i=trail.size();i>(size_t)cut;i--){int v=trail[i-1]/2;value[v]=-1;reason[v]=-1;}
        trail.resize(cut);head=min(head,trail.size());limits.resize(target);
    }
    pair<vector<int>,int>analyze(int conflict){
        vector<int>learned(1,-1),touched;int open=0,pivot=-1;int pos=trail.size()-1;
        do{
            for(int lit:clauses[conflict]){int v=lit/2;if(pivot>=0&&v==pivot/2)continue;if(!seen[v]&&level[v]>0){
                seen[v]=1;touched.push_back(v);activity[v]+=increment;
                if(activity[v]>1e100){for(auto&a:activity)a*=1e-100;increment*=1e-100;}
                if(level[v]==(int)limits.size())open++;else learned.push_back(lit);
            }}
            while(pos>=0&&!seen[trail[pos]/2])pos--;need(pos>=0);pivot=trail[pos--];seen[pivot/2]=0;open--;conflict=reason[pivot/2];
        }while(open>0);
        learned[0]=pivot^1;int back=0,best=1;
        for(int i=1;i<(int)learned.size();i++)if(level[learned[i]/2]>back){back=level[learned[i]/2];best=i;}
        if(learned.size()>1)swap(learned[1],learned[best]);for(int v:touched)seen[v]=0;
        return {move(learned),back};
    }
public:
    int variable(){int v=value.size();value.push_back(-1);level.push_back(0);reason.push_back(-1);phase.push_back(1);activity.push_back(0);seen.push_back(0);watches.resize(2*(v+1));return v;}
    void add(vector<int>c){
        cancel(0);if(inconsistent)return;vector<int>rest;
        for(int lit:c){if(truth(lit)==1)return;if(truth(lit)<0)rest.push_back(lit);}
        if(rest.empty()){inconsistent=true;return;}
        for(int lit:rest)activity[lit/2]+=.01;
        int id=keep(move(rest));if(clauses[id].size()==1)enqueue(clauses[id][0],id);
    }
    bool solve(){
        if(inconsistent)return false;int conflicts=0,restart=100,since=0;
        while(true){
            if((conflicts&255)==0)need(chrono::duration<double>(chrono::steady_clock::now()-start).count()<7.5);
            int conflict=propagate();
            if(conflict>=0){
                conflicts++;since++;if(limits.empty()){inconsistent=true;return false;}
                auto[learned,back]=analyze(conflict);cancel(back);int lit=learned[0],id=keep(move(learned));enqueue(lit,id);increment/=0.95;
            }else{
                if(since>=restart){cancel(0);since=0;restart=min(10000,restart*3/2);continue;}
                int v=-1;double best=-1;for(int i=0;i<(int)value.size();i++)if(value[i]<0&&activity[i]>best){best=activity[i];v=i;}
                if(v<0)return true;limits.push_back(trail.size());enqueue(2*v+(phase[v]?0:1),-1);
            }
        }
    }
    bool selected(int v)const{return value[v]==1;}
};
