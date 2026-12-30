#include <bits/stdc++.h>
using namespace std;
struct Rule{string left,right;bool returns;};
struct Execution{bool ok;string output;long long operations;};
Execution execute(const vector<Rule>&program,string value){
    int length=value.size();long long limit=2LL*max(2LL*length*length,50LL),operations=0;
    while(true){bool applied=false;for(const Rule&rule:program){size_t at=value.find(rule.left);if(at==string::npos)continue;if(++operations>limit)return {false,"",operations};
            if(rule.returns)return {true,rule.right,operations};value=value.substr(0,at)+rule.right+value.substr(at+rule.left.size());if((int)value.size()>4*length+20)return {false,"",operations};applied=true;break;}
        if(!applied)return {true,value,operations};
    }
}
int main(int argc,char**argv){
    auto finish=[](double p){cout<<fixed<<setprecision(6)<<"POINTS "<<max(0.0,min(100.0,p))<<'\n';return 0;};
    if(argc<4)return finish(0);error_code output_error;auto output_size=filesystem::file_size(argv[2],output_error);if(!output_error&&output_size>100000)return finish(0);ifstream in(argv[1]),out(argv[2],ios::binary),ref(argv[3]);unsigned tid;if(!(in>>tid))return finish(0);int tests,mode,ns,nt;double calibration=0;if(!(ref>>tests>>mode>>ns>>nt)||tests<1||tests>20||ns<1||nt<1||ns>100||nt>100)return finish(0);ref>>calibration;if(!isfinite(calibration)||abs(calibration)>1)return finish(0);
    vector<Rule>program;string line;while(getline(out,line)){if(!line.empty()&&line.back()=='\r')line.pop_back();if(program.size()>=1000||line.empty())return finish(0);if(count(line.begin(),line.end(),'=')!=1)return finish(0);
        for(char c:line)if(!isalnum((unsigned char)c)&&c!='='&&c!='('&&c!=')')return finish(0);size_t equal=line.find('=');Rule rule{line.substr(0,equal),line.substr(equal+1),false};if(rule.left.size()>3)return finish(0);
        if(rule.right.rfind("(return)",0)==0){rule.returns=true;rule.right=rule.right.substr(8);}for(char c:rule.right)if(c=='('||c==')')return finish(0);if(rule.right.size()>3)return finish(0);for(char c:rule.left)if(c=='('||c==')')return finish(0);program.push_back(rule);
    }
    mt19937 rng(tid);double total=0;
    auto run_test=[&](const string&s,const string&t,bool scored){string input=s+"S"+t;Execution result=execute(program,input);string expected=s.find(t)==string::npos?"0":"1";if(!result.ok||result.output!=expected)return false;if(!scored)return true;
        int l=input.size();double C=max(2LL*l*l,50LL),points;if(result.operations==0)points=100;else{double low=60.0*max(0.0,(2*C-result.operations)/C);points=low<=60?low:min(100.0,60.0+log(C/result.operations));}total+=points;return true;};
    const vector<pair<string,string>>edges={{"a","a"},{"a","b"},{"ab","a"},{"ab","ba"},{"abc","abc"},{"abc","cab"},{"cba","a"}};
    for(auto&[s,t]:edges)if(!run_test(s,t,false))return finish(0);
    for(int i=0;i<tests;++i){string s(ns,'a'),t(nt,'a');for(char&c:s)c=mode?char('a'+uniform_int_distribution<int>(0,2)(rng)):char('a'+rng()%3);for(char&c:t)c=mode?char('a'+uniform_int_distribution<int>(0,2)(rng)):char('a'+rng()%3);if(!run_test(s,t,true))return finish(0);}
    return finish(total/tests+calibration);
}
