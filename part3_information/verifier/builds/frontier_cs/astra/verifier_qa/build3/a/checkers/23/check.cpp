#include "common.hpp"
#include "generator.hpp"
struct Rule{string lhs,rhs;bool returns;};
struct Node{array<int,62>next;int fail=0,best=1001;Node(){next.fill(-1);}};
class Machine{
    vector<Node>nodes{Node()};vector<Rule>rules;int empty=1001;uint64_t work=0;clock_t started=clock();
    static int symbol(char c){if(c>='a'&&c<='z')return c-'a';if(c>='A'&&c<='Z')return c-'A'+26;if(c>='0'&&c<='9')return c-'0'+52;throw Invalid{};}
public:
    explicit Machine(vector<Rule>r):rules(move(r)){
        for(int i=0;i<(int)rules.size();++i){if(rules[i].lhs.empty()){empty=min(empty,i);continue;}int v=0;
            for(char c:rules[i].lhs){int a=symbol(c);if(nodes[v].next[a]<0){int next=nodes.size();nodes[v].next[a]=next;nodes.emplace_back();}v=nodes[v].next[a];}nodes[v].best=min(nodes[v].best,i);
        }
        queue<int>q;for(int a=0;a<62;++a){int v=nodes[0].next[a];if(v<0)nodes[0].next[a]=0;else q.push(v);}
        while(!q.empty()){int v=q.front();q.pop();int f=nodes[v].fail;nodes[v].best=min(nodes[v].best,nodes[f].best);
            for(int a=0;a<62;++a){int u=nodes[v].next[a];if(u<0)nodes[v].next[a]=nodes[f].next[a];else{nodes[u].fail=nodes[f].next[a];q.push(u);}}
        }
    }
    double evaluate(string s,const string&answer){
        int length=s.size(),C=max(2*length*length,50),limit=4*length+20,E=0;
        while(true){
            if((++work&4095)==0&&double(clock()-started)/CLOCKS_PER_SEC>7.5){cerr<<"A=B execution exceeded 7.5 CPU seconds; conservatively rejected\n";throw Invalid{};}
            int best=empty,pos=0,state=0;
            for(int i=0;i<(int)s.size()&&best!=0;++i){state=nodes[state].next[symbol(s[i])];int r=nodes[state].best;if(r<best){best=r;pos=i+1-rules[r].lhs.size();}}
            if(best==1001)break;
            need(E<2*C);++E;auto&r=rules[best];
            if(r.returns){s=r.rhs;break;}
            need(r.lhs!=r.rhs); // Such a rule would repeat forever.
            s.replace(pos,r.lhs.size(),r.rhs);need((int)s.size()<=limit);
        }
        need(s==answer);return minimizing(E,C,60.0*(2*C-E)/C);
    }
};
static vector<Rule> parseProgram(Reader&out){
    vector<Rule>r;string line;
    auto alnum=[](char c){return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9');};
    while(out.line(line,16)){
        need(r.size()<1000&&!line.empty());size_t p=line.find('=');need(p!=string::npos&&line.find('=',p+1)==string::npos);
        string a=line.substr(0,p),b=line.substr(p+1);bool ret=b.rfind("(return)",0)==0;if(ret)b.erase(0,8);
        need(a.size()<=3&&b.size()<=3);for(char c:a)need(alnum(c));for(char c:b)need(alnum(c));r.push_back({a,b,ret});
    }
    need(!r.empty());return r;
}
int main(int argc,char**argv){return checkedMain(argc,argv,[](Reader&in,Reader&out,const char*){
    auto tid=in.integer(0,2000000000);Machine machine(parseProgram(out));double sum=0;int count=0;
    TestStrings(tid).each([&](const string&s,const string&t){sum+=machine.evaluate(s+"S"+t,s.find(t)==string::npos?"0":"1");++count;});
    need(count>0);return sum/count;
});}
