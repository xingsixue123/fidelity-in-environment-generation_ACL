#include "common.hpp"
struct Rule{string from,to;bool ret;};
int letter(char c){if(c>='a'&&c<='z')return c-'a'+1;if(c>='A'&&c<='Z')return c-'A'+27;if(c>='0'&&c<='9')return c-'0'+53;return 0;}
// Maintain matches only within two characters of a rewrite. Labels preserve
// left-to-right order; rare relabeling rebuilds the match sets without changing it.
struct Machine {
    const vector<Rule>&rules;vector<int>first;int empty=-1;
    struct Node{int prev=0,next=0,ch=0;uint64_t label=0;};
    vector<Node>nodes;vector<int>spare;vector<set<pair<uint64_t,int>>>matches;set<int>available;
    int length=0,cap;uint64_t executions=0;clock_t started;
    Machine(const vector<Rule>&r):rules(r),first(63*63*63,-1),started(clock()){
        for(int i=0;i<int(r.size());++i){int key=0;for(char c:r[i].from)key=key*63+letter(c);if(key==0){if(empty<0)empty=i;}else if(first[key]<0)first[key]=i;}
    }
    void update(int node,bool add){if(!node)return;int key=0,u=node;for(int j=0;j<3&&u;++j,u=nodes[u].next){key=key*63+nodes[u].ch;int r=first[key];if(r<0)continue;auto p=make_pair(nodes[node].label,node);
            if(add){matches[r].insert(p);available.insert(r);}else{matches[r].erase(p);if(matches[r].empty())available.erase(r);}}
    }
    void relabel(){for(auto&s:matches)s.clear();available.clear();uint64_t step=UINT64_MAX/(length+2);int i=1;for(int u=nodes[0].next;u;u=nodes[u].next)nodes[u].label=step*i++;for(int u=nodes[0].next;u;u=nodes[u].next)update(u,true);}
    pair<string,int> execute(const string&input){length=input.size();cap=4*length+20;int limit=2*max(2*length*length,50);nodes.assign(cap+8,{});spare.clear();matches.clear();matches.resize(rules.size());available.clear();
        for(int i=1;i<=length;++i){nodes[i].prev=i-1;nodes[i].next=i==length?0:i+1;nodes[i].ch=letter(input[i-1]);}nodes[0].next=length?1:0;nodes[0].prev=length;for(int i=cap+7;i>length;--i)spare.push_back(i);relabel();
        int steps=0;while(true){int r=available.empty()?INT_MAX:*available.begin();if(empty>=0)r=min(r,empty);if(r==INT_MAX)break;require(steps<limit);++steps;
            if((++executions&65535)==0)require(double(clock()-started)/CLOCKS_PER_SEC<8.0);
            const auto&rule=rules[r];if(rule.ret)return {rule.to,steps};require(rule.from!=rule.to);int take=rule.from.size(),give=rule.to.size();require(length-take+give<=cap);
            int begin=take?matches[r].begin()->second:nodes[0].next;int left=take?nodes[begin].prev:0,right=begin;
            vector<int>removed;for(int j=0;j<take;++j){removed.push_back(right);right=nodes[right].next;}
            vector<int>affected=removed;if(left){affected.push_back(left);if(nodes[left].prev)affected.push_back(nodes[left].prev);}
            for(int u:affected)update(u,false);
            nodes[left].next=right;nodes[right].prev=left;for(int u:removed)spare.push_back(u);length-=take;
            uint64_t lo=left?nodes[left].label:0,hi=right?nodes[right].label:UINT64_MAX;
            bool rebuild=(hi-lo)/(give+1)==0;vector<int>inserted;int last=left;
            for(int j=0;j<give;++j){require(!spare.empty());int u=spare.back();spare.pop_back();nodes[u]={last,right,letter(rule.to[j]),rebuild?0:lo+(hi-lo)/(give+1)*(j+1)};nodes[last].next=u;nodes[right].prev=u;last=u;inserted.push_back(u);}
            length+=give;if(rebuild)relabel();else{if(left){update(left,true);if(nodes[left].prev)update(nodes[left].prev,true);}for(int u:inserted)update(u,true);}
        }
        string result;for(int u=nodes[0].next;u;u=nodes[u].next){int c=nodes[u].ch;result+=c<=26?'a'+c-1:c<=52?'A'+c-27:'0'+c-53;}return {result,steps};
    }
};
int main(int argc,char**argv){return run_checker(argc,argv,[](char**a){
    Reader in(a[1]),ref(a[3]);int tid=in.integer(0,2000000000);in.end();require(ref.integer(0,2000000000)==tid);int cases=ref.integer(1,1000);
    vector<pair<string,string>>tests;for(int i=0;i<cases;++i){string s=ref.token(1000),answer=ref.token(1);require(answer=="0"||answer=="1");tests.push_back({s,answer});}ref.end();
    auto source=lines(read_file(a[2],32000));require(source.size()<=1000);vector<Rule>rules;
    for(auto&s:source){size_t eq=s.find('=');require(eq!=string::npos&&s.find('=',eq+1)==string::npos);Rule r{s.substr(0,eq),s.substr(eq+1),false};if(r.to.rfind("(return)",0)==0){r.ret=true;r.to.erase(0,8);}require(r.from.size()<=3&&r.to.size()<=3);for(char c:r.from)require(letter(c));for(char c:r.to)require(letter(c));rules.push_back(r);}
    Machine machine(rules);long double sum=0;for(auto&[input,answer]:tests){auto[result,steps]=machine.execute(input);require(result==answer);long double C=max(2*int(input.size())*int(input.size()),50);sum+=minimize_score(steps,C,60*max(0.L,(2*C-steps)/C));}return sum/cases;
});}
