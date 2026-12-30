#include "common.h"
struct Rule{string a,b;bool ret;};
static int symbol(char c){if(c>='a'&&c<='z')return c-'a'+1;if(c>='A'&&c<='Z')return c-'A'+27;if(c>='0'&&c<='9')return c-'0'+53;throw Invalid();}
static int code(const string&s){int x=1;for(char c:s)x=x*63+symbol(c);return x;}
// Length-three patterns allow exact incremental matching. Occurrences are
// ordered by labels on a linked list; only two predecessor positions can
// acquire a different match after a replacement.
struct Machine{
    struct Node{char c=0;int prev=0,next=0;uint64_t label=0;array<int,3>matches{{-1,-1,-1}};};
    const vector<Rule>&rules;unordered_map<int,int>lookup;int empty=-1;
    vector<set<pair<uint64_t,int>>>occ;set<int>active;
    vector<Node>nodes;vector<int>freeNodes;int length=0;
    Machine(const vector<Rule>&r):rules(r),occ(r.size()){
        for(int i=0;i<(int)r.size();i++){if(r[i].a.empty()){if(empty<0)empty=i;}else lookup.emplace(code(r[i].a),i);}
    }
    int alloc(char c){int i;if(freeNodes.empty()){i=nodes.size();nodes.emplace_back();}else{i=freeNodes.back();freeNodes.pop_back();nodes[i]=Node();}nodes[i].c=c;return i;}
    void eraseMatches(int i){if(i<=1)return;for(int&r:nodes[i].matches)if(r>=0){occ[r].erase({nodes[i].label,i});if(occ[r].empty())active.erase(r);r=-1;}}
    void addMatches(int i){if(i<=1)return;int p=i,k=1;for(int j=0;j<3&&p!=1;j++,p=nodes[p].next){k=k*63+symbol(nodes[p].c);auto it=lookup.find(k);if(it!=lookup.end()){int r=it->second;nodes[i].matches[j]=r;occ[r].insert({nodes[i].label,i});active.insert(r);}}}
    void relabel(){for(auto&s:occ)s.clear();active.clear();uint64_t gap=UINT64_MAX/(length+2),label=gap;for(int i=nodes[0].next;i!=1;i=nodes[i].next){nodes[i].matches.fill(-1);nodes[i].label=label;label+=gap;}for(int i=nodes[0].next;i!=1;i=nodes[i].next)addMatches(i);}
    pair<string,int> run(const string&input,const Budget&budget){
        nodes.assign(2,Node());nodes[0].next=1;nodes[1].prev=0;nodes[1].label=UINT64_MAX;freeNodes.clear();length=input.size();int prev=0;for(char c:input){int i=alloc(c);nodes[prev].next=i;nodes[i].prev=prev;prev=i;}nodes[prev].next=1;nodes[1].prev=prev;relabel();int L=input.size(),cap=2*max(2*L*L,50),steps=0;
        for(;;){int rule=active.empty()?INT_MAX:*active.begin();if(empty>=0)rule=min(rule,empty);if(rule==INT_MAX){string value;for(int i=nodes[0].next;i!=1;i=nodes[i].next)value+=nodes[i].c;return {value,steps};}need(steps<cap);if((steps++&4095)==0)need(budget.available());const auto&r=rules[rule];if(r.ret)return {r.b,steps};need(r.a!=r.b);int at=r.a.empty()?nodes[0].next:occ[rule].begin()->second;int before=nodes[at].prev,after=at;vector<int>removed;for(size_t j=0;j<r.a.size();j++){removed.push_back(after);after=nodes[after].next;}int before2=before?nodes[before].prev:0;eraseMatches(before2);eraseMatches(before);for(int i:removed)eraseMatches(i);nodes[before].next=after;nodes[after].prev=before;for(int i:removed)freeNodes.push_back(i);length+=int(r.b.size())-int(r.a.size());need(length<=4*L+20);
            vector<int>inserted;int prev=before;uint64_t gap=(nodes[after].label-nodes[before].label)/(r.b.size()+1),label=nodes[before].label;for(char c:r.b){int i=alloc(c);label+=gap;nodes[i].label=label;nodes[prev].next=i;nodes[i].prev=prev;prev=i;inserted.push_back(i);}nodes[prev].next=after;nodes[after].prev=prev;if(gap==0&&!r.b.empty())relabel();else{addMatches(before2);addMatches(before);for(int i:inserted)addMatches(i);}
        }
    }
};
int main(int argc,char**argv){return finish([&](){need(argc==4);Reader in(argv[1]),out(argv[2],32768),ref(argv[3],1<<20);in.integer(0,2000000000);vector<Rule>rules;string line;while(out.line(line,32)){if(line.empty())continue;need(rules.size()<1000);size_t eq=line.find('=');need(eq!=string::npos&&line.find('=',eq+1)==string::npos);Rule r{line.substr(0,eq),line.substr(eq+1),false};if(r.b.rfind("(return)",0)==0){r.ret=true;r.b.erase(0,8);}need(r.a.size()<=3&&r.b.size()<=3);for(char c:r.a)symbol(c);for(char c:r.b)symbol(c);rules.push_back(r);}need(!rules.empty());int count=ref.integer(1,10000);Machine machine(rules);Budget budget;long double total=0,weights=0;for(int j=0;j<count;j++){long double weight=ref.real();need(weight>=0);string s=ref.token(998),t=ref.token(998);need(s.size()+t.size()+1<=1000);auto [value,steps]=machine.run(s+'S'+t,budget);need(value==(s.find(t)==string::npos?"0":"1"));double C=max(2.0*pow(s.size()+t.size()+1,2),50.0);total+=weight*minimize_score(steps,C,60*max(0.0,2-steps/C));weights+=weight;}need(weights>0);return double(total/weights);});}
