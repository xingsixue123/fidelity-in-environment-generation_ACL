#include "engine.hpp"
double check(int argc,char**argv){
    require(argc==4);Reader in(argv[1]),ref(argv[3]);long long tid=in.integer(0,2000000000);
    auto rules=readProgram(argv[2]);ABMachine machine(move(rules));
    require(ref.token()=="AB-SUITE-1");require(ref.integer(0,2000000000)==tid);int cases=ref.integer(1,10000);
    long double score=0,weight=0;clock_t start=clock();
    for(int i=0;i<cases;i++){
        long long w=ref.integer(1,1000000000000LL);string s=ref.token(998),t=ref.token(998);require(s.size()+t.size()+1<=1000);
        for(auto&str:{s,t})for(char c:str)require(c=='a'||c=='b'||c=='c');
        auto [ok,e]=machine.run(s+"S"+t,s.find(t)!=string::npos?'1':'0');require(ok);
        double C=max(2.0*pow(s.size()+t.size()+1,2),50.0);double p=minimizing(e,C,60*max(0.0,2-e/C));
        score+=w*(long double)p;weight+=w;
        require(double(clock()-start)/CLOCKS_PER_SEC<8.0);
    }
    ref.end();return double(score/weight);
}
int main(int argc,char**argv){try{points(check(argc,argv));}catch(...){points(0);}}
