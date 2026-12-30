#pragma once
// Small, self-contained CDCL solver with two watched literals and 1-UIP learning.
struct SAT {
    struct Clause {vector<int> lit;};
    int n; vector<Clause> clauses; vector<vector<int>> watch;
    vector<int> value,level,reason,trail,limits,phase; vector<double> activity;
    size_t qhead=0,literals=0; double increment=1;
    bool inconsistent=false,exhausted=false; clock_t started=clock();
    SAT(int vars):n(vars),watch(2*vars),value(vars,-1),level(vars),reason(vars,-1),phase(vars,0),activity(vars,0){}
    int eval(int p)const{return value[p/2]<0?-1:(value[p/2]^(p&1));}
    int depth()const{return limits.size();}
    bool enqueue(int p,int why){int v=p/2;if(value[v]>=0)return eval(p)==1;value[v]=1-(p&1);level[v]=depth();reason[v]=why;trail.push_back(p);return true;}
    void cancel(int d){if(depth()<=d)return;int mark=limits[d];for(int i=(int)trail.size()-1;i>=mark;--i){int v=trail[i]/2;phase[v]=value[v];value[v]=-1;reason[v]=-1;}trail.resize(mark);limits.resize(d);qhead=min(qhead,trail.size());}
    int raw(vector<int> c){int id=clauses.size();literals+=c.size();clauses.push_back({move(c)});auto& a=clauses.back().lit;if(a.size()>1){watch[a[0]^1].push_back(id);watch[a[1]^1].push_back(id);}return id;}
    void add(vector<int> c){
        cancel(0); if(inconsistent)return;sort(c.begin(),c.end());vector<int> a;
        for(int p:c){if(eval(p)==1)return;if(eval(p)==0)continue;if(!a.empty()&&a.back()==p)continue;if(!a.empty()&&a.back()==(p^1))return;a.push_back(p);activity[p/2]+=.01;}
        if(a.empty()){inconsistent=true;return;}int id=raw(move(a));if(clauses[id].lit.size()==1&&!enqueue(clauses[id].lit[0],id))inconsistent=true;
    }
    int propagate(){
        while(qhead<trail.size()){
            int p=trail[qhead++];auto& w=watch[p];size_t j=0;
            for(size_t i=0;i<w.size();++i){int id=w[i];auto& c=clauses[id].lit;int bad=p^1;if(c[0]==bad)swap(c[0],c[1]);
                if(eval(c[0])==1){w[j++]=id;continue;}
                int k=2;while(k<(int)c.size()&&eval(c[k])==0)++k;
                if(k<(int)c.size()){swap(c[1],c[k]);watch[c[1]^1].push_back(id);continue;}
                w[j++]=id;
                if(eval(c[0])==0||!enqueue(c[0],id)){for(++i;i<w.size();++i)w[j++]=w[i];w.resize(j);return id;}
            }
            w.resize(j);
        }
        return -1;
    }
    pair<vector<int>,int> analyze(int conflict){
        vector<int> learned(1,-1);vector<char> seen(n,0);int paths=0,p=-1,index=trail.size()-1;
        do {
            for(int q:clauses[conflict].lit){int v=q/2;if((p>=0&&v==p/2)||seen[v]||level[v]==0)continue;seen[v]=1;activity[v]+=increment;if(activity[v]>1e100){for(double& x:activity)x*=1e-100;increment*=1e-100;}if(level[v]==depth())++paths;else learned.push_back(q);}
            while(index>=0&&!seen[trail[index]/2])--index;
            need(index>=0);p=trail[index--];seen[p/2]=0;--paths;conflict=reason[p/2];
        }while(paths>0);
        learned[0]=p^1;int back=0;
        if(learned.size()>1){size_t best=1;for(size_t i=2;i<learned.size();++i)if(level[learned[i]/2]>level[learned[best]/2])best=i;swap(learned[1],learned[best]);back=level[learned[1]/2];}
        return {move(learned),back};
    }
    bool solve(){
        if(inconsistent)return false;
        int conflicts=0,since_restart=0,restart=100;
        while(true){
            if((conflicts&255)==0&&(double(clock()-started)/CLOCKS_PER_SEC>6.5||clauses.size()>150000||literals>8000000)){exhausted=true;return false;}
            int c=propagate();
            if(c>=0){
                ++conflicts;++since_restart;if(depth()==0){inconsistent=true;return false;}
                auto [learned,back]=analyze(c);cancel(back);int id=raw(move(learned));need(enqueue(clauses[id].lit[0],id));increment/=0.95;
                if(since_restart>=restart){cancel(0);since_restart=0;restart=min(10000,restart+restart/2);}
            }else{
                int v=-1;double best=-1;for(int i=0;i<n;++i)if(value[i]<0&&activity[i]>best){v=i;best=activity[i];}
                if(v<0)return true;
                limits.push_back(trail.size());enqueue(2*v+(phase[v]?0:1),-1);
            }
        }
    }
};
