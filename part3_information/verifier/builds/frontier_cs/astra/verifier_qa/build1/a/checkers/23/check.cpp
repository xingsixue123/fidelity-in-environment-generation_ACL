#include "common.hpp"
struct Rule {string lhs,rhs;bool returns;};
struct Interpreter {
    static constexpr int TABLE=266304;
    vector<Rule> rules;vector<int> ruleFor=vector<int>(TABLE,-1),counts;
    array<uint64_t,16> active{};unsigned words=0;int empty=-1;
    uint64_t executions=0;clock_t start=clock();
    static int letter(unsigned char c){if(c>='a'&&c<='z')return c-'a';if(c>='A'&&c<='Z')return c-'A'+26;if(c>='0'&&c<='9')return c-'0'+52;return -1;}
    static int code(const string&s){int v=letter(s[0]);if(s.size()==1)return v;v=v*64+letter(s[1]);if(s.size()==2)return 64+v;return 4160+v*64+letter(s[2]);}
    explicit Interpreter(vector<Rule> r):rules(move(r)),counts(rules.size()){
        for(int i=0;i<int(rules.size());++i){if(rules[i].lhs.empty()){if(empty<0)empty=i;}else{int key=code(rules[i].lhs);if(ruleFor[key]<0)ruleFor[key]=i;}}
    }
    void bit(int r,bool on){unsigned w=r/64;if(on){active[w]|=1ull<<(r%64);words|=1u<<w;}else{active[w]&=~(1ull<<(r%64));if(!active[w])words&=~(1u<<w);}}
    void change(int key,int delta){int r=ruleFor[key];if(r<0)return;int before=counts[r];counts[r]+=delta;if(!before&&counts[r])bit(r,true);else if(before&&!counts[r])bit(r,false);}
    void windows(const string&s,int lo,int hi,int delta){for(int i=max(0,lo);i<=hi&&i<int(s.size());++i){int v=letter(s[i]);change(v,delta);
        if(i+1<int(s.size())){v=v*64+letter(s[i+1]);change(64+v,delta);if(i+2<int(s.size()))change(4160+v*64+letter(s[i+2]),delta);}}}
    double evaluate(const string &input,bool answer){
        fill(counts.begin(),counts.end(),0);active.fill(0);words=0;if(empty>=0)bit(empty,true);
        string s=input;windows(s,0,int(s.size())-1,1);int L=s.size(),C=max(2*L*L,50),E=0,maxlen=4*L+20;
        while(words){int w=__builtin_ctz(words),id=w*64+__builtin_ctzll(active[w]);const auto &r=rules[id];require(E<2*C);++E;
            if((++executions&65535)==0 && double(clock()-start)/CLOCKS_PER_SEC>8.0){cerr<<"A=B simulation exceeded the 8-second CPU budget; conservative zero.\n";throw Invalid();}
            if(r.returns){s=r.rhs;break;}
            require(r.lhs!=r.rhs);size_t pos=s.find(r.lhs);require(pos!=string::npos);
            require(s.size()-r.lhs.size()+r.rhs.size()<=size_t(maxlen));
            windows(s,int(pos)-2,int(pos)+int(r.lhs.size())-1,-1);
            s.replace(pos,r.lhs.size(),r.rhs);
            windows(s,int(pos)-2,int(pos)+int(r.rhs.size())-1,1);
        }
        require(s==(answer?"1":"0"));return minimizing(E,C,60*max(0.0,double(2*C-E)/C));
    }
};
// Generator reconstruction. Exact RNG and hand-picked cases were not supplied;
// see DECISIONS.md. No external data or reference file is consulted.
struct Generator {
    mt19937 rng;
    explicit Generator(uint32_t seed):rng(seed){}
    unsigned pick(unsigned n){return rng()%n;}
    string randomString(int n){string s;while(n--)s+=char('a'+pick(3));return s;}
    template<class F> void generate(int family,F emit){
        if(family==1){emit("a","a");emit("a","b");emit("abc","bc");emit("ab","abc");}
        else if(family==2){for(int i=0;i<100;++i){string s=randomString(10);int l=pick(10),len=1+pick(10-l);string t=s.substr(l,len);
            if(pick(10)<6){int p=pick(t.size());t[p]='a'+(t[p]-'a'+1+pick(2))%3;}emit(s,t);}}
        else if(family==3||family==4){for(int i=0;i<100;++i){string s=randomString(10);int a=1+pick(10),b=1+pick(10);if(family==3)emit(s.substr(10-a),s.substr(10-b));else emit(s.substr(0,a),s.substr(0,b));}}
        else if(family==5){emit(string(99,'c')+"a",string(9,'c')+"b");emit(string(99,'c')+"a",string(9,'c')+"a");}
        else if(family==6){emit(string(599,'c')+"a",string(99,'c')+"b");string s=randomString(500);emit(s,s.substr(125,250));}
        else if(family>=7&&family<=16){vector<string> strings;
            for(int len=1,power=3;len<=6;++len,power*=3)for(int i=0;i<power;++i){int value=i;string s(len,'a');for(int j=len-1;j>=0;--j){s[j]+=(value%3);value/=3;}strings.push_back(s);}
            size_t total=strings.size()*strings.size(),block=family-7,lo=total*block/10,hi=total*(block+1)/10;
            for(size_t i=lo;i<hi;++i)emit(strings[i/strings.size()],strings[i%strings.size()]);
        }else throw GraderError("unsupported A=B Tid family (expected 1 through 16)");
    }
};
#ifndef AB_INTERPRETER_LIBRARY
int main(int argc,char **argv){return run_checker(argc,argv,[](char **a){
    Reader in(a[1]),out(a[2],20000);int tid=in.integer(0,2000000000);vector<Rule> rules;string line;
    while(out.line(line,32)){require(!line.empty()&&rules.size()<1000);size_t eq=line.find('=');require(eq!=string::npos&&line.find('=',eq+1)==string::npos);
        Rule r{line.substr(0,eq),line.substr(eq+1),false};if(r.rhs.rfind("(return)",0)==0){r.returns=true;r.rhs.erase(0,8);}
        require(r.lhs.size()<=3&&r.rhs.size()<=3);for(unsigned char c:r.lhs)require(Interpreter::letter(c)>=0);for(unsigned char c:r.rhs)require(Interpreter::letter(c)>=0);rules.push_back(r);}
    require(!rules.empty());Interpreter interpreter(move(rules));Generator generator(tid/100);double sum=0;int count=0;
    generator.generate(tid%100,[&](const string&s,const string&t){sum+=interpreter.evaluate(s+"S"+t,s.find(t)!=string::npos);++count;});
    require(count>0);return sum/count;
});}
#endif
