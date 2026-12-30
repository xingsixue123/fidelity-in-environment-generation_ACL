#include <bits/stdc++.h>
using namespace std;

struct Instruction { string from,to; bool returning; };

static vector<string> words;
static void buildWords() {
    if (!words.empty()) return;
    string s="a";
    for (int len=1;len<=6;++len) {
        int count=1;for(int i=0;i<len;++i)count*=3;
        for(int x=0;x<count;++x){int y=x;s.resize(len);for(int i=len-1;i>=0;--i)s[i]='a'+y%3,y/=3;words.push_back(s);}
    }
}
static string randomWord(mt19937 &rng,int len) { string s(len,'a');for(char &c:s)c='a'+rng()%3;return s; }
static vector<pair<string,string>> generate(long long tid) {
    int family=tid%100;uint32_t seed=tid/100;mt19937 rng(seed);
    vector<pair<string,string>> tests;
    auto add=[&](string s,string t){tests.push_back({move(s),move(t)});};
    if(family==1){
        add("abc","abc");add("abc","bc");add("abc","ac");add("abc","cab");
    }else if(family==2){
        for(int i=0;i<100;++i){string s=randomWord(rng,10);int l=rng()%10,r=l+1+rng()%(10-l);string t=s.substr(l,r-l);if(rng()%100<60&&!t.empty())t[rng()%t.size()]='a'+rng()%3;add(s,t);}
    }else if(family==3||family==4){
        for(int i=0;i<100;++i){string base=randomWord(rng,10);int len=1+rng()%12;string part;if(len<=10)part=family==3?base.substr(10-len):base.substr(0,len);else part=base+(family==3?base.substr(0,len-10):base.substr(10-(len-10)));if(rng()%2)swap(base,part);add(base,part);}
    }else if(family==5){
        add(string(99,'c')+"a",string(9,'c')+"b");add(string(99,'c')+"a",string(9,'c')+"a");
    }else if(family==6){
        add(string(599,'c')+"a",string(99,'c')+"b");string s=randomWord(rng,500);add(s,s.substr(125,250));
    }else{
        buildWords();int block=max(0,min(9,family-7));long long total=1LL*words.size()*words.size();
        long long begin=total*block/10,end=total*(block+1)/10,W=words.size();
        for(long long z=begin;z<end;++z)add(words[z/W],words[z%W]);
    }
    return tests;
}

int main(int argc,char **argv){
    auto fail=[]{puts("POINTS 0");return 0;};if(argc<3)return fail();
    ifstream in(argv[1]);long long tid;if(!(in>>tid)||tid<0||tid>2000000000LL)return fail();
    error_code sizeError;
    if (!filesystem::file_size(argv[2],sizeError) && !sizeError) return fail();
    if (!sizeError && filesystem::file_size(argv[2],sizeError)>100000) return fail();
    ifstream out(argv[2],ios::binary);vector<Instruction> program;string line;
    auto alnum=[](unsigned char c){return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9');};
    while(getline(out,line)){
        if(!line.empty()&&line.back()=='\r')line.pop_back();
        if(line.empty()||program.size()>=1000)return fail();
        size_t eq=line.find('=');if(eq==string::npos||line.find('=',eq+1)!=string::npos||eq>3)return fail();
        Instruction ins{line.substr(0,eq),"",false};string rhs=line.substr(eq+1);
        for(char c:ins.from)if(!alnum(c))return fail();
        if(rhs.rfind("(return)",0)==0){ins.returning=true;rhs.erase(0,8);}
        if(rhs.size()>3)return fail();
        for(char c:rhs)if(!alnum(c))return fail();
        ins.to=rhs;program.push_back(ins);
    }
    if(!out.eof())return fail();
    auto tests=generate(tid);double scoreSum=0;
    for(auto &[s,t]:tests){
        string current=s+"S"+t,expected=s.find(t)!=string::npos?"1":"0";
        int L=current.size(),C=max(2*L*L,50),limit=2*C,maxLength=2*(2*L+10),executions=0;bool bad=false,terminated=false;
        while(true){
            bool applied=false;
            for(auto &ins:program){
                size_t at=current.find(ins.from);if(at==string::npos)continue;
                ++executions;if(executions>limit){bad=true;break;}
                if(ins.returning){current=ins.to;applied=true;terminated=true;break;}
                current.replace(at,ins.from.size(),ins.to);applied=true;
                if((int)current.size()>maxLength){bad=true;break;}
                break;
            }
            if(bad||terminated||!applied)break;
        }
        if(bad||current!=expected)return fail();
        double low=60*max(0.0,(2.0*C-executions)/C);
        scoreSum+=executions==0?100:(low<=60?low:min(100.0,60+log(double(C)/executions)));
    }
    printf("POINTS %.10f\n",tests.empty()?0.0:scoreSum/tests.size());
}
