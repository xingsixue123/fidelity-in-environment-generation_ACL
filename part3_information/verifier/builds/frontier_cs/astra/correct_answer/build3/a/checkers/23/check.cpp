#include "common.h"
struct Rule{string lhs,rhs;bool ret;};
int symbol(char c){if(c>='a'&&c<='z')return c-'a'+1;if(c>='A'&&c<='Z')return c-'A'+27;if(c>='0'&&c<='9')return c-'0'+53;return 0;}
struct Interpreter{
    struct Node{char c=0;int prev=0,next=0;uint64_t label=0;};
    vector<Rule> rules;vector<int> lookup;int emptyRule=INT_MAX;
    vector<Node> node;vector<int> freeids;vector<set<pair<uint64_t,int>>> occ;set<int> active;
    int head=0,tail=0,length=0,cap;clock_t started=clock();
    Interpreter(vector<Rule> r):rules(move(r)),lookup(64*64*64,-1),occ(rules.size()){
        for(int i=0;i<(int)rules.size();i++){
            int code=0;for(char c:rules[i].lhs)code=code*64+symbol(c);
            if(!code)emptyRule=min(emptyRule,i);else if(lookup[code]<0)lookup[code]=i;
        }
    }
    void matches(int id,bool add){
        int code=0,p=id;for(int j=0;j<3&&p;j++,p=node[p].next){
            code=code*64+symbol(node[p].c);int r=lookup[code];if(r<0)continue;
            if(add){occ[r].insert({node[id].label,id});active.insert(r);}
            else{occ[r].erase({node[id].label,id});if(occ[r].empty())active.erase(r);}
        }
    }
    void relabel(){
        active.clear();for(auto& s:occ)s.clear();uint64_t step=UINT64_MAX/(length+1),label=step;
        for(int p=head;p;p=node[p].next){node[p].label=label;label+=step;}
        for(int p=head;p;p=node[p].next)matches(p,true);
    }
    string state(){string s;s.reserve(length);for(int p=head;p;p=node[p].next)s+=node[p].c;return s;}
    int execute(const string& input,const string& expected){
        int L=input.size(),C=max(2*L*L,50);cap=4*L+20;
        node.assign(cap+1,{});freeids.clear();head=tail=length=0;
        for(int i=cap;i>0;i--)freeids.push_back(i);
        for(char c:input){int id=freeids.back();freeids.pop_back();node[id].c=c;node[id].prev=tail;if(tail)node[tail].next=id;else head=id;tail=id;length++;}
        relabel();unordered_set<string> checkpoints;
        for(int steps=0;;steps++){
            if((steps&4095)==0&&double(clock()-started)/CLOCKS_PER_SEC>8.0){
                fputs("A=B execution exceeded its internal CPU budget; conservative zero.\n",stderr);throw Invalid();
            }
            int r=active.empty()?emptyRule:min(emptyRule,*active.begin());
            if(r==INT_MAX){require(state()==expected);return steps;}
            require(steps<2*C);const Rule& rule=rules[r];
            if(rule.ret){require(rule.rhs==expected);return steps+1;}
            require(rule.lhs!=rule.rhs);
            if(steps%1024==0){require(checkpoints.insert(state()).second);}
            int start=rule.lhs.empty()?head:occ[r].begin()->second;
            int before=start?node[start].prev:tail,after=start;
            for(size_t j=0;j<rule.lhs.size();j++)after=node[after].next;
            int newlen=length-(int)rule.lhs.size()+(int)rule.rhs.size();require(newlen<=cap);
            uint64_t lo=before?node[before].label:0,hi=after?node[after].label:UINT64_MAX;
            if(hi-lo<=rule.rhs.size()){relabel();lo=before?node[before].label:0;hi=after?node[after].label:UINT64_MAX;}
            vector<int> affected;if(before){affected.push_back(before);if(node[before].prev)affected.push_back(node[before].prev);}
            for(int id:affected)matches(id,false);
            for(int p=start;p!=after;){matches(p,false);int next=node[p].next;freeids.push_back(p);p=next;}
            if(before)node[before].next=after;else head=after;if(after)node[after].prev=before;else tail=before;
            uint64_t gap=(hi-lo)/(rule.rhs.size()+1);int last=before;
            vector<int> inserted;
            for(char c:rule.rhs){int id=freeids.back();freeids.pop_back();lo+=gap;node[id]={c,last,after,lo};if(last)node[last].next=id;else head=id;last=id;inserted.push_back(id);}
            if(after)node[after].prev=last;else tail=last;
            length=newlen;for(int id:affected)matches(id,true);for(int id:inserted)matches(id,true);
        }
    }
};
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a)->long double{
    Reader in(a[1]),out(a[2],20000),ref(a[3]);in.integer(0,2000000000);
    vector<Rule> rules;string line;
    while(out.line(line,16)){
        require(!line.empty()&&rules.size()<1000);size_t p=line.find('=');require(p!=string::npos&&line.find('=',p+1)==string::npos);
        Rule r{line.substr(0,p),line.substr(p+1),false};if(r.rhs.rfind("(return)",0)==0){r.ret=true;r.rhs.erase(0,8);}
        require(r.lhs.size()<=3&&r.rhs.size()<=3);for(char c:r.lhs)require(symbol(c));for(char c:r.rhs)require(symbol(c));rules.push_back(r);
    }
    require(!rules.empty());int cases=ref.integer(1,10000);Interpreter vm(move(rules));long double total=0;
    for(int i=0;i<cases;i++){
        string s=ref.token(1000);size_t p=s.find('S');require(p>0&&p+1<s.size()&&s.find('S',p+1)==string::npos);
        string expected=s.substr(0,p).find(s.substr(p+1))==string::npos?"0":"1";
        int e=vm.execute(s,expected);long double C=max(2*(int)s.size()*(int)s.size(),50);total+=minimize_score(e,C,60*max(0.L,2-e/C));
    }
    ref.end();return total/cases;
});}
