#include "common.h"
struct Rule {string left,right;bool ret=false;};
int symbol(char c){if(c>='a'&&c<='z')return c-'a'+1;if(c>='A'&&c<='Z')return c-'A'+27;if(c>='0'&&c<='9')return c-'0'+53;throw Invalid();}
int code(const string& s){int z=0;for(char c:s)z=63*z+symbol(c);return z;}
struct Node {int prev=-1,next=-1;char ch=0;uint64_t order=0;};
struct Order {
    const vector<Node>* nodes=nullptr;
    bool operator()(int a,int b)const{return (*nodes)[a].order<(*nodes)[b].order;}
};
// Rule lookup only depends on three adjacent characters. Ordered occurrence
// sets make each local rewrite independent of the number of program lines.
class Interpreter {
    const vector<Rule>& rules;vector<int> ruleFor;
    vector<Node> nodes;vector<int> freeIds;vector<set<int,Order>> occ;
    array<uint64_t,16> active{};int first=-1,length=0,empty=-1;clock_t start;
    void on(int r){active[r/64]|=uint64_t(1)<<(r%64);}
    void off(int r){active[r/64]&=~(uint64_t(1)<<(r%64));}
    int earliest(){for(int i=0;i<16;i++)if(active[i])return i*64+__builtin_ctzll(active[i]);return -1;}
    void update(int id,bool add){
        if(id<0)return;int x=id,z=0;
        for(int j=0;j<3&&x>=0;j++,x=nodes[x].next){z=63*z+symbol(nodes[x].ch);int r=ruleFor[z];if(r<0)continue;
            if(add){occ[r].insert(id);on(r);}else{occ[r].erase(id);if(occ[r].empty())off(r);}}
    }
    void relabel(){uint64_t step=UINT64_MAX/(length+2),key=step;for(int x=first;x>=0;x=nodes[x].next){nodes[x].order=key;key+=step;}}
    bool result(char wanted){return length==1&&nodes[first].ch==wanted;}
public:
    Interpreter(const vector<Rule>& r,clock_t begin):rules(r),ruleFor(250047,-1),nodes(4030),start(begin){
        for(size_t i=0;i<r.size();i++){
            if(r[i].left.empty()){if(empty<0)empty=i;}
            else {int z=code(r[i].left);if(ruleFor[z]<0)ruleFor[z]=i;}
            occ.emplace_back(Order{&nodes});
        }
    }
    pair<bool,int> run(const string& input,char wanted){
        for(auto& s:occ)s.clear();active.fill(0);if(empty>=0)on(empty);freeIds.clear();
        for(int i=4029;i>=int(input.size());i--)freeIds.push_back(i);
        length=input.size();first=0;
        for(int i=0;i<length;i++)nodes[i]={i-1,i+1<length?i+1:-1,input[i],0};relabel();
        for(int i=0;i<length;i++)update(i,true);
        int C=max(2*int(input.size())*int(input.size()),50),limit=4*input.size()+20,steps=0;
        while(true){
            if((steps&4095)==0)require(double(clock()-start)/CLOCKS_PER_SEC<8.0);
            int r=earliest();if(r<0)return {result(wanted),steps};if(steps==2*C)return {false,steps};++steps;
            const Rule& rule=rules[r];if(rule.ret)return {rule.right==string(1,wanted),steps};
            if(rule.left==rule.right)return {false,steps};
            int target=rule.left.empty()?first:*occ[r].begin();
            int before=target<0?-1:nodes[target].prev;
            int before2=before<0?-1:nodes[before].prev;
            update(before2,false);update(before,false);
            vector<int> removed;int after=target;
            for(size_t j=0;j<rule.left.size();j++){require(after>=0);removed.push_back(after);update(after,false);after=nodes[after].next;}
            int newLength=length-int(rule.left.size())+int(rule.right.size());if(newLength>limit)return {false,steps};
            for(int id:removed)freeIds.push_back(id);
            if(before>=0)nodes[before].next=after;else first=after;if(after>=0)nodes[after].prev=before;
            length-=removed.size();
            uint64_t lo=before<0?0:nodes[before].order,hi=after<0?UINT64_MAX:nodes[after].order;
            if(hi-lo<=rule.right.size()){relabel();lo=before<0?0:nodes[before].order;hi=after<0?UINT64_MAX:nodes[after].order;}
            uint64_t step=(hi-lo)/(rule.right.size()+1);vector<int> added;int prev=before;
            for(size_t j=0;j<rule.right.size();j++){
                require(!freeIds.empty());int id=freeIds.back();freeIds.pop_back();nodes[id]={prev,after,rule.right[j],lo+step*(j+1)};
                if(prev>=0)nodes[prev].next=id;else first=id;prev=id;added.push_back(id);
            }
            if(after>=0)nodes[after].prev=prev;length=newLength;
            update(before2,true);update(before,true);for(int id:added)update(id,true);
        }
    }
};
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a){
    clock_t start=clock();Tokens in(a[1]);in.integer(0,2000000000);in.end();
    auto program=lines(read_file(a[2],20000));require(program.size()<=1000);vector<Rule> rules;
    for(auto& line:program){size_t e=line.find('=');require(e!=string::npos&&line.find('=',e+1)==string::npos);
        Rule r;r.left=line.substr(0,e);r.right=line.substr(e+1);
        if(r.right.rfind("(return)",0)==0){r.ret=true;r.right.erase(0,8);}
        require(r.left.size()<=3&&r.right.size()<=3);for(char c:r.left)symbol(c);for(char c:r.right)symbol(c);rules.push_back(move(r));}
    Tokens ref(a[3],1u<<20);int cases=ref.integer(1,2000);Interpreter engine(rules,start);double sum=0;
    for(int i=0;i<cases;i++){
        string s(ref.next(1000));size_t sep=s.find('S');require(s.size()>=3&&sep>0&&sep+1<s.size()&&s.find('S',sep+1)==string::npos);
        for(size_t j=0;j<s.size();j++)if(j!=sep)require(s[j]>='a'&&s[j]<='c');
        char wanted=s.substr(0,sep).find(s.substr(sep+1))==string::npos?'0':'1';
        auto [valid,steps]=engine.run(s,wanted);require(valid);int C=max(2*int(s.size())*int(s.size()),50);
        sum+=minimizing(steps,C,60*max(0.0,double(2*C-steps)/C));
    }
    ref.end();return sum/cases;
});}
