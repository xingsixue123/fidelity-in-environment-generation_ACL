#pragma once
// Small watched-literal CDCL solver. Literal 2*v is positive; 2*v+1 is negative.
// Learned clauses survive the addition of loop-blocking clauses.
struct SAT {
    int n;vector<vector<int>> clauses,watch;vector<int> value,level,reason,trail,limits,phase;
    vector<double> activity;double bump=1;size_t qhead=0,literalCount=0;clock_t started;int ticks=0;
    SAT(int n):n(n),watch(2*n),value(n,-1),level(n),reason(n,-1),phase(n,0),activity(n),started(clock()){}
    void budget(){if((++ticks&1023)==0&&double(clock()-started)/CLOCKS_PER_SEC>8.0){fputs("Number Loop search exceeded its internal CPU budget; conservative zero.\n",stderr);throw Invalid();}}
    int val(int lit){return value[lit/2]<0?-1:(value[lit/2]^(lit&1));}
    int add(vector<int> c){
        literalCount+=c.size();
        if(clauses.size()>=200000||literalCount>5000000){fputs("Number Loop search exceeded its internal memory budget; conservative zero.\n",stderr);throw Invalid();}
        int id=clauses.size();clauses.push_back(move(c));if(clauses[id].size()>1){watch[clauses[id][0]].push_back(id);watch[clauses[id][1]].push_back(id);}return id;
    }
    bool enqueue(int lit,int r){if(val(lit)>=0)return val(lit)==1;int v=lit/2;value[v]=1-(lit&1);phase[v]=value[v];level[v]=limits.size();reason[v]=r;trail.push_back(lit);return true;}
    int propagate(){
        while(qhead<trail.size()){
            budget();int f=trail[qhead++]^1;auto& ws=watch[f];size_t i=0;
            while(i<ws.size()){
                int id=ws[i];auto& c=clauses[id];if(c[0]==f)swap(c[0],c[1]);require(c[1]==f);
                if(val(c[0])==1){i++;continue;}
                size_t j=2;while(j<c.size()&&val(c[j])==0)j++;
                if(j<c.size()){swap(c[1],c[j]);watch[c[1]].push_back(id);ws[i]=ws.back();ws.pop_back();continue;}
                if(val(c[0])==0)return id;
                enqueue(c[0],id);i++;
            }
        }return -1;
    }
    void cancel(int l){
        if((int)limits.size()<=l)return;
        size_t keep=limits[l];
        for(size_t i=keep;i<trail.size();i++){value[trail[i]/2]=-1;reason[trail[i]/2]=-1;}
        trail.resize(keep);limits.resize(l);qhead=min(qhead,keep);
    }
    bool solve(){
        fill(value.begin(),value.end(),-1);fill(reason.begin(),reason.end(),-1);fill(level.begin(),level.end(),0);trail.clear();limits.clear();qhead=0;
        for(int i=0;i<(int)clauses.size();i++){if(clauses[i].empty())return false;if(clauses[i].size()==1&&!enqueue(clauses[i][0],i))return false;}
        int conflicts=0,nextRestart=100;
        while(true){
            budget();int conflict=propagate();
            if(conflict>=0){
                if(limits.empty())return false;
                vector<int> learned(1,-1);vector<char> seen(n);int open=0,p=-1,idx=(int)trail.size()-1,id=conflict;
                do{
                    require(id>=0);
                    for(int lit:clauses[id]){
                        int v=lit/2;if((p>=0&&v==p/2)||seen[v]||level[v]==0)continue;
                        seen[v]=1;activity[v]+=bump;if(level[v]==(int)limits.size())open++;else learned.push_back(lit);
                    }
                    while(idx>=0&&!seen[trail[idx]/2])idx--;
                    require(idx>=0);p=trail[idx--];seen[p/2]=0;open--;id=reason[p/2];
                }while(open>0);
                learned[0]=p^1;int back=0;
                for(size_t j=1;j<learned.size();j++)if(level[learned[j]/2]>back){back=level[learned[j]/2];swap(learned[1],learned[j]);}
                cancel(back);int cid=add(move(learned));require(enqueue(clauses[cid][0],cid));
                bump*=1.05;if(bump>1e100){for(double& a:activity)a*=1e-100;bump*=1e-100;}
                if(++conflicts>=nextRestart){cancel(0);nextRestart=conflicts+100+conflicts/10;}
            }else{
                int v=-1;for(int j=0;j<n;j++)if(value[j]<0&&(v<0||activity[j]>activity[v]))v=j;
                if(v<0)return true;
                limits.push_back(trail.size());enqueue(2*v+(phase[v]?0:1),-1);
            }
        }
    }
};
