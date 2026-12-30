#include "common.hpp"
struct Rule{string lhs,rhs;bool halt;};
static int symbol(char c){if(c>='a'&&c<='z')return c-'a'+1;if(c>='A'&&c<='Z')return c-'A'+27;if(c>='0'&&c<='9')return c-'0'+53;return 0;}
struct Machine {
    struct Node{int prev=0,next=1,ch=0;uint64_t label=0;};
    struct Order{const vector<Node>*p;bool operator()(int a,int b)const{return (*p)[a].label<(*p)[b].label;}};
    const vector<Rule>&rules;const vector<int>&lookup;
    vector<Node>nodes;vector<int>freeids;vector<set<int,Order>>occ;set<int>ready;int empty_rule,len=0,limit;
    Machine(const vector<Rule>&r,const vector<int>&look,int empty,const string&initial,int cap):rules(r),lookup(look),nodes(cap+10),empty_rule(empty),limit(cap){
        for(size_t i=0;i<r.size();i++)occ.emplace_back(Order{&nodes});
        for(int i=(int)nodes.size()-1;i>=2;i--)freeids.push_back(i);
        nodes[0].next=1;nodes[1].prev=0;nodes[1].label=UINT64_MAX;
        int prev=0;for(char c:initial){int id=take();nodes[id].ch=symbol(c);nodes[id].prev=prev;nodes[prev].next=id;prev=id;len++;}
        nodes[prev].next=1;nodes[1].prev=prev;relabel();
        for(int id=nodes[0].next;id!=1;id=nodes[id].next)update(id,true);
    }
    int take(){need(!freeids.empty());int i=freeids.back();freeids.pop_back();return i;}
    void relabel(){uint64_t step=UINT64_MAX/(len+1);int k=0;for(int id=nodes[0].next;id!=1;id=nodes[id].next)nodes[id].label=step*(++k);}
    void update(int id,bool add){
        if(id<2)return;int code=0,cur=id;
        for(int k=0;k<3&&cur!=1;k++,cur=nodes[cur].next){code=code*63+nodes[cur].ch;int r=lookup[code];if(r<0)continue;
            if(add){bool was=occ[r].empty();occ[r].insert(id);if(was)ready.insert(r);}
            else{occ[r].erase(id);if(occ[r].empty())ready.erase(r);}
        }
    }
    string value()const{string s;for(int i=nodes[0].next;i!=1;i=nodes[i].next){int c=nodes[i].ch;s+=c<=26?'a'+c-1:c<=52?'A'+c-27:'0'+c-53;}return s;}
    pair<string,int>run(int maxsteps){
        int steps=0;
        while(true){int r=ready.empty()?INT_MAX:*ready.begin();r=min(r,empty_rule);if(r==INT_MAX)return {value(),steps};need(steps<maxsteps);steps++;
            const Rule&rule=rules[r];if(rule.halt){need((int)rule.rhs.size()<=limit);return {rule.rhs,steps};}
            need(rule.lhs!=rule.rhs); // Identical replacement can never terminate.
            int remove=rule.lhs.size(),add=rule.rhs.size();need(len-remove+add<=limit);
            int at=remove?*occ[r].begin():nodes[0].next;
            int prev=nodes[at].prev,prev2=nodes[prev].prev;
            update(prev,false);if(prev2!=prev)update(prev2,false);
            vector<int>removed;int after=at;
            for(int k=0;k<remove;k++){update(after,false);removed.push_back(after);after=nodes[after].next;}
            nodes[prev].next=after;nodes[after].prev=prev;len-=remove;
            for(int id:removed)freeids.push_back(id);
            // Relabeling preserves all set orderings: relative order never changes.
            if(nodes[after].label-nodes[prev].label<=(uint64_t)add)relabel();
            uint64_t gap=(nodes[after].label-nodes[prev].label)/(add+1),base=nodes[prev].label;
            vector<int>inserted;int last=prev;
            for(int k=0;k<add;k++){int id=take();nodes[id]={last,after,symbol(rule.rhs[k]),base+gap*(k+1)};nodes[last].next=id;last=id;inserted.push_back(id);}
            nodes[last].next=after;nodes[after].prev=last;len+=add;
            update(prev,true);if(prev2!=prev)update(prev2,true);for(int id:inserted)update(id,true);
        }
    }
};
int main(int argc,char**argv){return checked(argc,argv,[](char**v)->long double{
    Reader in(v[1]),out(v[2],32000),ref(v[3]);long long seed=in.integer(0,2000000000);(void)seed;
    vector<Rule>rules;vector<int>lookup(250047,-1);int empty=INT_MAX;string line;
    while(out.line(line,32)){
        need(rules.size()<1000&&!line.empty());size_t eq=line.find('=');need(eq!=string::npos&&line.find('=',eq+1)==string::npos);
        string lhs=line.substr(0,eq),rhs=line.substr(eq+1);bool halt=rhs.rfind("(return)",0)==0;if(halt)rhs=rhs.substr(8);
        need(lhs.size()<=3&&rhs.size()<=3);for(char c:lhs)need(symbol(c));for(char c:rhs)need(symbol(c));
        int code=0;for(char c:lhs)code=code*63+symbol(c);int id=rules.size();if(lhs.empty())empty=min(empty,id);else if(lookup[code]<0)lookup[code]=id;
        rules.push_back({lhs,rhs,halt});
    }
    need(!rules.empty());int cases=ref.integer(1,10000);long double sum=0;
    for(int c=0;c<cases;c++){
        string s=ref.token(1000);size_t sep=s.find('S');need(sep!=string::npos&&sep>0&&sep+1<s.size()&&s.find('S',sep+1)==string::npos);
        for(char ch:s)need(ch=='S'||ch=='a'||ch=='b'||ch=='c');int L=s.size(),C=max(2*L*L,50);
        string answer=s.substr(0,sep).find(s.substr(sep+1))!=string::npos?"1":"0";
        Machine machine(rules,lookup,empty,s,4*L+20);auto[result,E]=machine.run(2*C);need(result==answer);
        sum+=minimize_score(E,C,60*max(0.L,2-(long double)E/C));
    }
    ref.end();return sum/cases;
});}
