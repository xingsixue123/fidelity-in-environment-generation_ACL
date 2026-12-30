#include "../common.hpp"
struct Rule {string lhs,rhs;bool ret;};
static int letter(char c){if(c>='a'&&c<='z')return c-'a'+1;if(c>='A'&&c<='Z')return c-'A'+27;if(c>='0'&&c<='9')return c-'0'+53;throw Invalid();}
struct Interpreter {
    const vector<Rule>&rules;vector<int>table;int empty_rule=1001;
    clock_t started=clock();uint64_t work=0;
    explicit Interpreter(const vector<Rule>&r):rules(r),table(63*63*63,1001){
        for(int i=int(r.size())-1;i>=0;--i){int code=0;for(char c:r[i].lhs)code=code*63+letter(c);if(code==0)empty_rule=i;else table[code]=i;}
    }
    double execute(const string&initial,const string&answer){
        int L=initial.size(),C=max(2*L*L,50),capacity=4*L+20;
        struct Node {int prev=0,next=0,rule=1001;char ch=0;uint64_t order=0;};
        vector<Node>nodes(capacity+1);vector<int>free;for(int i=capacity;i>=1;--i)free.push_back(i);
        set<tuple<int,uint64_t,int>>ready;
        auto erase=[&](int v){if(v&&nodes[v].rule<1001)ready.erase({nodes[v].rule,nodes[v].order,v});};
        auto refresh=[&](int v){if(!v)return;int code=0,rule=1001,p=v;for(int j=0;j<3&&p;++j,p=nodes[p].next){code=code*63+letter(nodes[p].ch);rule=min(rule,table[code]);}nodes[v].rule=rule;if(rule<1001)ready.emplace(rule,nodes[v].order,v);};
        int size=0,last=0;for(char c:initial){int v=free.back();free.pop_back();nodes[v].ch=c;nodes[v].prev=last;nodes[last].next=v;last=v;++size;}nodes[0].prev=last;
        auto relabel=[&](){ready.clear();uint64_t step=UINT64_MAX/(size+1),order=step;for(int v=nodes[0].next;v;v=nodes[v].next){nodes[v].order=order;order+=step;}for(int v=nodes[0].next;v;v=nodes[v].next)refresh(v);};
        relabel();int steps=0;
        auto finish=[&](const string&s){require(s==answer);return minimizing(steps,C,60*max(0.0,2.0-double(steps)/C));};
        while(true){
            if((++work&4095)==0)require(double(clock()-started)/CLOCKS_PER_SEC<8.0);
            int rule=empty_rule,pos=nodes[0].next;
            if(!ready.empty()&&get<0>(*ready.begin())<rule){rule=get<0>(*ready.begin());pos=get<2>(*ready.begin());}
            if(rule==1001){string result;for(int v=nodes[0].next;v;v=nodes[v].next)result+=nodes[v].ch;return finish(result);}
            require(steps<2*C);++steps;const auto&r=rules[rule];if(r.ret)return finish(r.rhs);
            require(r.lhs!=r.rhs);int newsize=size-int(r.lhs.size())+int(r.rhs.size());require(newsize<=capacity);
            int before=pos?nodes[pos].prev:nodes[0].prev;if(r.lhs.empty())before=0;
            int prev2=before?nodes[before].prev:0;erase(before);erase(prev2);
            int after=pos;for(size_t j=0;j<r.lhs.size();++j){require(after);int v=after;after=nodes[v].next;erase(v);free.push_back(v);}
            nodes[before].next=after;nodes[after].prev=before;
            uint64_t lo=before?nodes[before].order:0,hi=after?nodes[after].order:UINT64_MAX;
            uint64_t step=(hi-lo)/(r.rhs.size()+1);vector<int>made;int tail=before;
            for(char ch:r.rhs){int v=free.back();free.pop_back();nodes[v]={tail,after,1001,ch,lo+step*(made.size()+1)};nodes[tail].next=v;tail=v;made.push_back(v);}
            nodes[tail].next=after;nodes[after].prev=tail;size=newsize;
            if(step==0&&!made.empty())relabel();else{refresh(prev2);refresh(before);for(int v:made)refresh(v);}
        }
    }
};
int main(int argc,char**argv){return run_checker(argc,argv,[](char**a){
    Reader in(a[1]),ref(a[3],1024*1024);in.integer(0,2000000000);auto ls=lines(read_file(a[2],32768));require(!ls.empty()&&ls.size()<=1000);vector<Rule>rules;
    for(auto&s:ls){size_t eq=s.find('=');require(eq!=string::npos&&s.find('=',eq+1)==string::npos);Rule r{s.substr(0,eq),s.substr(eq+1),false};if(r.rhs.compare(0,8,"(return)")==0){r.ret=true;r.rhs.erase(0,8);}require(r.lhs.size()<=3&&r.rhs.size()<=3);for(char c:r.lhs)letter(c);for(char c:r.rhs)letter(c);rules.push_back(r);}
    Interpreter vm(rules);int tests=ref.integer(1,10000);double total=0;
    for(int i=0;i<tests;++i){string s=ref.token(1000);size_t p=s.find('S');require(p>0&&p+1<s.size()&&s.find('S',p+1)==string::npos);string answer=s.substr(0,p).find(s.substr(p+1))!=string::npos?"1":"0";total+=vm.execute(s,answer);}
    ref.end();return total/tests;
});}
