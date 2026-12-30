#pragma once
// Small CDCL SAT engine. Literals are 2*variable (positive), xor 1 (negative).
struct SAT {
    struct Clause {vector<int>lits;};
    int n;vector<Clause>clauses;vector<vector<int>>watch;
    vector<int>value,level,reason,trail,limits,phase;vector<double>activity;
    size_t qhead=0;double increment=1;bool inconsistent=false,exhausted=false;
    clock_t start=clock();chrono::steady_clock::time_point wall=chrono::steady_clock::now();
    uint64_t work=0,literalCount=0;
    explicit SAT(int n):n(n),watch(2*n),value(n,-1),level(n),reason(n,-1),phase(n,0),activity(n){}
    int val(int lit)const{return value[lit/2]<0?-1:value[lit/2]^(lit&1);}
    bool enqueue(int lit,int why){int v=lit/2;if(value[v]>=0)return val(lit)==1;value[v]=1-(lit&1);level[v]=limits.size();reason[v]=why;trail.push_back(lit);return true;}
    void cancel(int lev){if(int(limits.size())<=lev)return;int end=limits[lev];for(int i=int(trail.size())-1;i>=end;--i){int v=trail[i]/2;phase[v]=value[v];value[v]=-1;reason[v]=-1;}trail.resize(end);limits.resize(lev);qhead=min(qhead,trail.size());}
    bool budget(){
        if((++work&4095)!=0)return true;
        if(double(clock()-start)/CLOCKS_PER_SEC>7.5||chrono::duration<double>(chrono::steady_clock::now()-wall).count()>17||clauses.size()>500000){exhausted=true;return false;}return true;
    }
    int insert(vector<int>lits){literalCount+=lits.size();if(literalCount>8000000||clauses.size()>500000)exhausted=true;int id=clauses.size();clauses.push_back({move(lits)});auto &a=clauses.back().lits;if(a.size()>1){watch[a[0]].push_back(id);watch[a[1]].push_back(id);}return id;}
    void add(vector<int>lits){
        cancel(0);if(inconsistent)return;sort(lits.begin(),lits.end());vector<int>a;
        for(int l:lits){if(val(l)==1)return;if(val(l)==0)continue;if(!a.empty()&&a.back()==l)continue;if(!a.empty()&&a.back()==(l^1))return;a.push_back(l);}
        if(a.empty()){inconsistent=true;return;}int id=insert(move(a));if(clauses[id].lits.size()==1&&!enqueue(clauses[id].lits[0],id))inconsistent=true;
    }
    int propagate(){
        while(qhead<trail.size()){
            if(!budget())return -1;
            int falselit=trail[qhead++]^1;auto &ws=watch[falselit];size_t write=0;
            for(size_t i=0;i<ws.size();++i){int id=ws[i];auto &c=clauses[id].lits;if(c[0]==falselit)swap(c[0],c[1]);
                if(val(c[0])==1){ws[write++]=id;continue;}
                int next=-1;for(int k=2;k<int(c.size());++k)if(val(c[k])!=0){next=k;break;}
                if(next>=0){swap(c[1],c[next]);watch[c[1]].push_back(id);continue;}
                ws[write++]=id;
                if(val(c[0])==0||!enqueue(c[0],id)){for(++i;i<ws.size();++i)ws[write++]=ws[i];ws.resize(write);return id;}
            }
            ws.resize(write);
        }
        return -1;
    }
    pair<vector<int>,int> analyze(int conflict){
        vector<int>learnt(1);vector<char>seen(n);int paths=0,p=-1,index=trail.size()-1;
        do {
            const auto &c=clauses[conflict].lits;
            for(int l:c){int v=l/2;if((p>=0&&v==p/2)||seen[v]||level[v]==0)continue;seen[v]=1;activity[v]+=increment;
                if(activity[v]>1e100){for(double &a:activity)a*=1e-100;increment*=1e-100;}
                if(level[v]==int(limits.size()))++paths;else learnt.push_back(l);
            }
            while(index>=0&&!seen[trail[index]/2])--index;
            if(index<0)throw GraderError{"SAT conflict analysis invariant"};
            p=trail[index--];seen[p/2]=0;--paths;conflict=reason[p/2];
        }while(paths>0);
        learnt[0]=p^1;int back=0;
        for(int i=1;i<int(learnt.size());++i)if(level[learnt[i]/2]>back){back=level[learnt[i]/2];swap(learnt[1],learnt[i]);}
        return {move(learnt),back};
    }
    bool solve(){
        if(inconsistent||exhausted)return false;int conflicts=0,restart=128;
        while(true){int conflict=propagate();if(exhausted)return false;
            if(conflict>=0){if(limits.empty()){inconsistent=true;return false;}
                auto [learnt,back]=analyze(conflict);cancel(back);int l=learnt[0],id=insert(move(learnt));enqueue(l,id);increment*=1.05;
                if(++conflicts>=restart){cancel(0);restart+=restart/2;}
            }else{
                int best=-1;for(int v=0;v<n;++v)if(value[v]<0&&(best<0||activity[v]>activity[best]))best=v;
                if(best<0)return true;limits.push_back(trail.size());enqueue(2*best+(phase[best]?0:1),-1);
            }
        }
    }
};
