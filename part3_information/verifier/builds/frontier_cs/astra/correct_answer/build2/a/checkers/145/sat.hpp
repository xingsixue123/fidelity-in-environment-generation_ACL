#pragma once
// Incremental CDCL SAT, watched literals, first-UIP learning and phase saving.
struct SAT {
    struct Clause {std::vector<int> lits;};
    std::vector<Clause> clauses;
    std::vector<std::vector<int>> watch;
    std::vector<int> val,level,reason,trail,limits,phase;
    std::vector<double> activity;
    std::vector<unsigned char> seen;
    size_t head=0,literal_count=0;bool ok=true;double increment=1;
    clock_t started=clock();uint64_t work=0;
    static int idx(int l){return 2*(abs(l)-1)+(l<0);}
    int new_var(){int v=val.size()+1;val.push_back(-1);level.push_back(0);reason.push_back(-1);phase.push_back(0);activity.push_back(0);seen.push_back(0);watch.resize(2*v);return v;}
    void budget(){if((++work&4095)==0)require(double(clock()-started)/CLOCKS_PER_SEC<8.0);}
    int value(int l)const{int v=val[abs(l)-1];return v<0?-1:(l>0?v:1-v);}
    bool enqueue(int l,int why){int v=abs(l)-1;if(val[v]>=0)return value(l)==1;val[v]=l>0;level[v]=limits.size();reason[v]=why;trail.push_back(l);return true;}
    int attach(std::vector<int> c){require(clauses.size()<250000&&literal_count+c.size()<12000000);literal_count+=c.size();int id=clauses.size();clauses.push_back({std::move(c)});auto&l=clauses.back().lits;if(l.size()>=2){watch[idx(l[0])].push_back(id);watch[idx(l[1])].push_back(id);}return id;}
    int propagate(){
        while(head<trail.size()){
            int p=trail[head++];auto&ws=watch[idx(-p)];size_t j=0;
            for(size_t i=0;i<ws.size();++i){budget();int ci=ws[i];auto&c=clauses[ci].lits;
                if(c[0]==-p)std::swap(c[0],c[1]);
                if(value(c[0])==1){ws[j++]=ci;continue;}
                size_t t=2;while(t<c.size()&&value(c[t])==0)++t;
                if(t<c.size()){std::swap(c[1],c[t]);watch[idx(c[1])].push_back(ci);continue;}
                ws[j++]=ci;
                if(!enqueue(c[0],ci)){while(++i<ws.size())ws[j++]=ws[i];ws.resize(j);return ci;}
            }ws.resize(j);
        }return -1;
    }
    void cancel(int lev){if((int)limits.size()<=lev)return;size_t pos=limits[lev];for(size_t i=trail.size();i>pos;){int v=abs(trail[--i])-1;phase[v]=val[v];val[v]=-1;reason[v]=-1;}trail.resize(pos);head=std::min(head,pos);limits.resize(lev);}
    void add(std::vector<int> c){
        cancel(0);if(!ok)return;std::sort(c.begin(),c.end(),[](int a,int b){return abs(a)!=abs(b)?abs(a)<abs(b):a<b;});std::vector<int>d;
        for(int l:c){if(value(l)==1)return;if(value(l)==0)continue;if(!d.empty()&&abs(d.back())==abs(l)){if(d.back()!=l)return;continue;}d.push_back(l);}
        if(d.empty()){ok=false;return;}int ci=attach(std::move(d));if(clauses[ci].lits.size()==1)ok=enqueue(clauses[ci].lits[0],ci);
        if(ok&&propagate()>=0)ok=false;
    }
    std::vector<int> analyze(int conflict,int&back){
        std::vector<int> learnt(1),touched;int paths=0,p=0;int pos=int(trail.size())-1;
        do {require(conflict>=0);for(int l:clauses[conflict].lits){int v=abs(l)-1;if(abs(l)==abs(p)||seen[v]||level[v]==0)continue;seen[v]=1;touched.push_back(v);activity[v]+=increment;if(level[v]==(int)limits.size())++paths;else learnt.push_back(l);}
            while(pos>=0&&!seen[abs(trail[pos])-1])--pos;
            require(pos>=0);p=trail[pos--];int v=abs(p)-1;seen[v]=0;--paths;conflict=reason[v];
        }while(paths>0);
        learnt[0]=-p;back=0;size_t best=1;for(size_t i=1;i<learnt.size();++i)if(level[abs(learnt[i])-1]>back){back=level[abs(learnt[i])-1];best=i;}
        if(learnt.size()>1)std::swap(learnt[1],learnt[best]);
        for(int v:touched)seen[v]=0;
        increment*=1.05;if(increment>1e100){for(double&x:activity)x*=1e-100;increment*=1e-100;}return learnt;
    }
    bool solve(std::vector<int>&model){
        if(!ok)return false;
        int conflicts=0,restart=100;
        while(true){budget();int c=propagate();if(c>=0){
            if(limits.empty()){ok=false;return false;}
            int back;auto learned=analyze(c,back);cancel(back);int ci=attach(std::move(learned));require(enqueue(clauses[ci].lits[0],ci));
            if(++conflicts>=restart){cancel(0);conflicts=0;restart=std::min(10000,restart+restart/2);}
        }else{
            int v=-1;for(size_t i=0;i<val.size();++i)if(val[i]<0&&(v<0||activity[i]>activity[v]))v=i;
            if(v<0){model=val;cancel(0);return true;}
            limits.push_back(trail.size());enqueue(phase[v]?v+1:-v-1,-1);
        }}
    }
};
