#include "../common.hpp"
struct Ins{string a,b;bool ret;};
static vector<Ins> prog;
static unordered_map<string,pair<int,string>> cache;
static chrono::steady_clock::time_point began;
static long long work=0;
static bool run(const string& s,const string& t,double& score){
    string cur=s+"S"+t;int L=cur.size(),C=max(2*L*L,50),limit=2*C,lengthLimit=2*(2*L+10),steps=0;
    string target=s.find(t)!=string::npos?"1":"0";
    unordered_set<uint64_t> seen;
    while(true){
        if((++work&4095)==0&&chrono::duration<double>(chrono::steady_clock::now()-began).count()>8.0)return false;
        if(cur.size()>(size_t)lengthLimit || steps>limit)return false;
        if(!seen.insert(hash<string>{}(cur)).second)return false;
        auto it=cache.find(cur);int cmd;string next;
        if(it!=cache.end()){cmd=it->second.first;next=it->second.second;}
        else{
            cmd=-1;next=cur;
            for(int j=0;j<(int)prog.size();j++){
                auto pos=cur.find(prog[j].a);
                if(pos!=string::npos){cmd=j;
                    if(prog[j].ret)next=prog[j].b;
                    else next.replace(pos,prog[j].a.size(),prog[j].b);
                    break;
                }
            }
            if(cache.size()<600000)cache.emplace(cur,make_pair(cmd,next));
        }
        if(cmd<0){if(cur!=target)return false;break;}
        steps++;
        if(steps>limit||next.size()>(size_t)lengthLimit)return false;
        cur=move(next);
        if(prog[cmd].ret){if(cur!=target)return false;break;}
    }
    double low=60.0*max(0.0,(2.0*C-steps)/C);
    score=minscore(steps,C,low);return true;
}
static string randstr(mt19937& rng,int len){string s;for(int i=0;i<len;i++)s.push_back("abc"[rng()%3]);return s;}
int main(int argc,char**argv){
    if(argc<4){answer(0);return 0;}Scan in(argv[1]);long long tid;if(!in.integer(tid)){answer(0);return 0;}
    ifstream f(argv[2],ios::binary);if(!f){answer(0);return 0;}
    f.seekg(0,ios::end);if(f.tellg()>50000){answer(0);return 0;}f.seekg(0);
    string line;while(getline(f,line)){
        if(!line.empty()&&line.back()=='\r')line.pop_back();
        if(line.empty()||prog.size()>=1000){answer(0);return 0;}
        for(char c:line)if(!isalnum((unsigned char)c)&&c!='='&&c!='('&&c!=')'){answer(0);return 0;}
        size_t eq=line.find('=');if(eq==string::npos||line.find('=',eq+1)!=string::npos){answer(0);return 0;}
        string lhs=line.substr(0,eq),rhs=line.substr(eq+1);bool ret=false;
        if(rhs.rfind("(return)",0)==0){rhs=rhs.substr(8);ret=true;}
        if(lhs.size()>3||rhs.size()>3){answer(0);return 0;}
        for(char c:lhs+rhs)if(c=='('||c==')'){answer(0);return 0;}
        prog.push_back({lhs,rhs,ret});
    }
    if(prog.empty()){answer(0);return 0;}
    began=chrono::steady_clock::now();int family=tid%100;mt19937 rng(tid/100);double sum=0;int count=0;
    auto evaluate=[&](const string& s,const string& t){double val=0;if(!run(s,t,val))return false;sum+=val;count++;return true;};
    if(family==1){
        for(auto p:vector<pair<string,string>>{{"abc","b"},{"abc","ac"},{"ababa","aba"},{"ababa","abb"}})if(!evaluate(p.first,p.second)){answer(0);return 0;}
    }else if(family==2){
        for(int i=0;i<100;i++){
            string s=randstr(rng,10);int l=rng()%10,r=l+1+rng()%(10-l);string t=s.substr(l,r-l);
            if(rng()%10<6){int j=rng()%t.size();t[j]="abc"[(t[j]-'a'+1+rng()%2)%3];}
            if(!evaluate(s,t)){answer(0);return 0;}
        }
    }else if(family==3||family==4){
        for(int i=0;i<100;i++){
            string base=randstr(rng,10);int length=1+rng()%10;
            string part=family==3?base.substr(10-length):base.substr(0,length);
            string s,t;
            if(rng()%100<55){s=base;t=part;}else{s=part;t=base;}
            if(!evaluate(s,t)){answer(0);return 0;}
        }
    }else if(family==5){
        if(!evaluate(string(99,'c')+"a",string(9,'c')+"b")||!evaluate(string(99,'c')+"a",string(9,'c')+"a")){answer(0);return 0;}
    }else if(family==6){
        string s=randstr(rng,500);
        if(!evaluate(string(599,'c')+"a",string(99,'c')+"b")||!evaluate(s,s.substr(125,250))){answer(0);return 0;}
    }else if(family>=7&&family<=16){
        vector<string> words;
        for(int len=1;len<=6;len++){
            int total=1;for(int i=0;i<len;i++)total*=3;
            for(int j=0;j<total;j++){int x=j;string s(len,'a');for(int i=len-1;i>=0;i--){s[i]="abc"[x%3];x/=3;}words.push_back(move(s));}
        }
        long long total=1LL*words.size()*words.size(),start=(family-7)*total/10,end=(family-6)*total/10;
        for(long long k=start;k<end;k++)if(!evaluate(words[k/words.size()],words[k%words.size()])){answer(0);return 0;}
    }else{answer(0);return 0;}
    answer(count?sum/count:0);
}
