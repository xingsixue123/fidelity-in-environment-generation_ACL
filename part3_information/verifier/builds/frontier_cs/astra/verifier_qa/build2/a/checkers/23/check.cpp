#include "common.hpp"
#include "generator.hpp"
struct Rule {string left,right;bool ret;};
struct Summary {int steps,peak;bool answer;};
struct Machine {
    vector<Rule>rules;vector<int>table=vector<int>(64*64*64,1001);int empty=1001;
    unordered_map<string,Summary>memo;
    clock_t start=clock();chrono::steady_clock::time_point wall=chrono::steady_clock::now();uint64_t executions=0;
    static char code(char c){if(c>='a'&&c<='z')return c-'a'+1;if(c>='A'&&c<='Z')return c-'A'+27;return c-'0'+53;}
    static bool alnum(char c){return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9');}
    static string encode(string s){for(char &c:s)c=code(c);return s;}
    void add(string line) {
        require(rules.size()<1000);size_t eq=line.find('=');require(eq!=string::npos&&line.find('=',eq+1)==string::npos);
        string a=line.substr(0,eq),b=line.substr(eq+1);bool ret=b.rfind("(return)",0)==0;if(ret)b.erase(0,8);
        require(a.size()<=3&&b.size()<=3);for(char c:a)require(alnum(c));for(char c:b)require(alnum(c));
        a=encode(a);b=encode(b);int id=rules.size();rules.push_back({a,b,ret});
        if(a.empty())empty=min(empty,id);
        else {int key=0;for(size_t j=0;j<a.size();++j)key+=int(a[j])<<(6*j);table[key]=min(table[key],id);}
    }
    double run(string s,bool expected) {
        int initial=s.size(),C=max(2*initial*initial,50),steps=0,peak=initial;
        s=encode(s);vector<pair<string,int>>path;path.reserve(128);Summary tail{};bool haveTail=false,completePath=true;
        while(true) {
            require(steps<=2*C&&peak<=4*initial+20);
            if((++executions&4095)==0&&(double(clock()-start)/CLOCKS_PER_SEC>7.5||chrono::duration<double>(chrono::steady_clock::now()-wall).count()>17)) {
                cerr<<"CHECKER_LIMIT: A=B evaluation did not finish; awarding zero\n";throw Invalid{};
            }
            auto known=memo.find(s);
            if(known!=memo.end()){tail=known->second;haveTail=true;break;}
            if(path.size()<4096&&s.size()<=128)path.emplace_back(s,steps);else completePath=false;
            int best=empty,pos=0;
            for(int p=0;p<int(s.size());++p){int key=(unsigned char)s[p],id=table[key];if(id<best){best=id;pos=p;}
                if(p+1<int(s.size())){key|=int((unsigned char)s[p+1])<<6;id=table[key];if(id<best){best=id;pos=p;}}
                if(p+2<int(s.size())){key|=int((unsigned char)s[p+2])<<12;id=table[key];if(id<best){best=id;pos=p;}}
                if(best==0)break;
            }
            if(best==1001){require(s==encode("0")||s==encode("1"));tail={0,int(s.size()),s==encode("1")};haveTail=true;break;}
            require(steps<2*C);const auto &r=rules[best];++steps;
            if(r.ret){require(r.right==encode("0")||r.right==encode("1"));tail={0,int(r.right.size()),r.right==encode("1")};haveTail=true;break;}
            require(r.left!=r.right); // Re-executing the same first applicable identity never terminates.
            s.replace(pos,r.left.size(),r.right);peak=max(peak,int(s.size()));
        }
        require(haveTail&&tail.answer==expected&&steps+tail.steps<=2*C&&max(peak,tail.peak)<=4*initial+20);
        int totalSteps=steps+tail.steps;
        if(completePath){int suffixPeak=tail.peak;
            for(auto it=path.rbegin();it!=path.rend();++it){suffixPeak=max(suffixPeak,int(it->first.size()));
                if(memo.size()<200000)memo.emplace(it->first,Summary{totalSteps-it->second,suffixPeak,tail.answer});}
        }
        return minimize_score(totalSteps,C,60.0*max(0.0,(2.0*C-totalSteps)/C));
    }
};
double check(const char *ip,const char *op,const char*) {
    Reader in(ip),out(op,1ull<<20);uint32_t tid=in.integer(0,2000000000);Machine machine;string line;
    while(out.line(line,32))machine.add(line);
    require(!machine.rules.empty());double sum=0;int count=0;
    generate_cases(tid,[&](const string &s,bool answer){sum+=machine.run(s,answer);++count;});
    require(count>0);return sum/count;
}
