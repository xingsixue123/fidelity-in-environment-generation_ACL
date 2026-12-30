#include "common.hpp"
struct Rule {string lhs,rhs; bool ret;};
// A linked implicit treap. Each character caches the earliest rule whose
// left-hand side begins there; a subtree caches the earliest such rule anywhere.
// A rewrite changes at most five of these caches, regardless of string length.
struct Machine {
    static constexpr int INF=1000000;
    struct Node {int l=0,r=0,p=0,prev=0,next=0,size=1,rule=INF,best=INF; uint32_t priority=0; unsigned char ch=0;};
    vector<Node> a; vector<int> free_ids;
    const vector<int>& lookup; const vector<Rule>& rules; int empty_rule,root=0,head=0;
    uint32_t rng=0x243f6a88;
    Machine(const vector<int>& table,const vector<Rule>& program,int empty,int cap):a(cap+8),lookup(table),rules(program),empty_rule(empty) {
        a[0].size=0; for(int i=cap+7;i>=1;--i)free_ids.push_back(i);
    }
    static int code(unsigned char c){if(c>='a'&&c<='z')return c-'a'+1;if(c>='A'&&c<='Z')return c-'A'+27;return c-'0'+53;}
    uint32_t random(){rng^=rng<<13; rng^=rng>>17; rng^=rng<<5; return rng;}
    void pull(int u){if(!u)return; a[u].size=1+a[a[u].l].size+a[a[u].r].size; a[u].best=min({a[u].rule,a[a[u].l].best,a[a[u].r].best});}
    int make(char c){need(!free_ids.empty()); int u=free_ids.back();free_ids.pop_back();a[u]=Node{};a[u].ch=c;a[u].priority=random();return u;}
    int merge(int l,int r) {
        if(!l){if(r)a[r].p=0;return r;} if(!r){a[l].p=0;return l;}
        if(a[l].priority>a[r].priority){a[l].r=merge(a[l].r,r);a[a[l].r].p=l;pull(l);a[l].p=0;return l;}
        a[r].l=merge(l,a[r].l);a[a[r].l].p=r;pull(r);a[r].p=0;return r;
    }
    pair<int,int> split(int u,int k) {
        if(!u)return {0,0};
        if(a[a[u].l].size>=k){auto [l,r]=split(a[u].l,k);a[u].l=r;if(r)a[r].p=u;pull(u);a[u].p=0;if(l)a[l].p=0;return {l,u};}
        auto [l,r]=split(a[u].r,k-a[a[u].l].size-1);a[u].r=l;if(l)a[l].p=u;pull(u);a[u].p=0;if(r)a[r].p=0;return {u,r};
    }
    void update(int u) {
        if(!u)return;
        int v=u,key=0,best=INF;
        for(int k=0;k<3&&v;++k,v=a[v].next){key=key*64+code(a[v].ch);best=min(best,lookup[key]);}
        a[u].rule=best; for(int p=u;p;p=a[p].p)pull(p);
    }
    void initialize(const string& s) {
        int prev=0; for(char c:s){int u=make(c);a[u].prev=prev;if(prev)a[prev].next=u;else head=u;prev=u;root=merge(root,u);}
        for(int u=head;u;u=a[u].next)update(u);
    }
    int first_match(int rule) const {
        int u=root; while(u){if(a[a[u].l].best==rule)u=a[u].l;else if(a[u].rule==rule)return u;else u=a[u].r;}throw Invalid{};
    }
    int rank(int u) const {int k=a[a[u].l].size;while(a[u].p){int p=a[u].p;if(a[p].r==u)k+=a[a[p].l].size+1;u=p;}return k;}
    void replace(int start,const Rule& rule) {
        int pos=rule.lhs.empty()?0:rank(start),before=rule.lhs.empty()?0:a[start].prev,after=rule.lhs.empty()?head:start;
        vector<int> removed;
        for(size_t j=0;j<rule.lhs.size();++j){removed.push_back(after);after=a[after].next;}
        auto [left,rest]=split(root,pos);auto [discard,right]=split(rest,rule.lhs.size());(void)discard;
        for(int u:removed)free_ids.push_back(u);
        vector<int> added; int mid=0,prev=before;
        for(char c:rule.rhs){int u=make(c);added.push_back(u);a[u].prev=prev;if(prev)a[prev].next=u;else head=u;prev=u;mid=merge(mid,u);}
        if(prev)a[prev].next=after;else head=after;if(after)a[after].prev=prev;
        root=merge(merge(left,mid),right);
        for(int u:added)update(u);
        update(before); if(before)update(a[before].prev);
    }
    string result() const {string s;for(int u=head;u;u=a[u].next)s.push_back(a[u].ch);return s;}
};
long double solve(char** av) {
    Tokens in(av[1],64); in.integer(0,2000000000);in.finish();
    auto program=lines(read_file(av[2],17000));need(!program.empty()&&program.size()<=1000);
    vector<Rule> rules; vector<int> lookup(1<<18,Machine::INF); int empty=Machine::INF;
    auto alnum=[](const string& s){for(unsigned char c:s)if(!((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')))return false;return true;};
    for(const auto& s:program) {
        size_t p=s.find('=');need(p!=string::npos&&s.find('=',p+1)==string::npos);
        Rule r{s.substr(0,p),s.substr(p+1),false};
        if(r.rhs.rfind("(return)",0)==0){r.ret=true;r.rhs.erase(0,8);}
        need(r.lhs.size()<=3&&r.rhs.size()<=3&&alnum(r.lhs)&&alnum(r.rhs));
        int i=rules.size();rules.push_back(r);
        if(r.lhs.empty())empty=min(empty,i);
        else{int key=0;for(char c:r.lhs)key=key*64+Machine::code(c);lookup[key]=min(lookup[key],i);}
    }
    auto tests=lines(read_file(av[3],2<<20));need(!tests.empty());
    long double total=0;clock_t began=clock();uint64_t total_steps=0;
    for(const string& s:tests) {
        need(s.size()>=3&&s.size()<=1000);size_t sep=s.find('S');need(sep>0&&sep+1<s.size()&&s.find('S',sep+1)==string::npos);
        for(size_t i=0;i<s.size();++i)if(i!=sep)need(s[i]>='a'&&s[i]<='c');
        string expected=s.substr(0,sep).find(s.substr(sep+1))!=string::npos?"1":"0";
        int C=max(2*(int)s.size()*(int)s.size(),50),limit=2*C,maxlen=4*s.size()+20;
        Machine machine(lookup,rules,empty,maxlen);machine.initialize(s); int executed=0;string result;
        while(true) {
            int ri=min(empty,machine.a[machine.root].best);
            if(ri==Machine::INF){result=machine.result();break;}
            need(executed<limit);++executed;++total_steps;
            if((total_steps&4095)==0)need(double(clock()-began)/CLOCKS_PER_SEC<7.5);
            const auto& rule=rules[ri];
            if(rule.ret){result=rule.rhs;break;}
            need(rule.lhs!=rule.rhs); // Deterministic unchanged state cannot terminate.
            need(machine.a[machine.root].size-(int)rule.lhs.size()+(int)rule.rhs.size()<=maxlen);
            machine.replace(rule.lhs.empty()?machine.head:machine.first_match(ri),rule);
        }
        need(result==expected);total+=minimize_score(executed,C,60*max(0.L,(2.L*C-executed)/C));
    }
    return total/tests.size();
}
int main(int c,char** v){return run_checker(c,v,solve);}
