#pragma once
// The original generator was not supplied. This reproducible reconstruction
// follows the owner's family sizes/pairs; see DECISIONS.md for missing details.
struct TestStrings {
    int family; mt19937 rng;
    explicit TestStrings(uint32_t tid):family(tid%100),rng(tid/100){}
    string randomString(int n){string s;while(n--)s+=char('a'+rng()%3);return s;}
    template<class F> void each(F test){
        if(family==1){for(auto p:vector<pair<string,string>>{{"a","a"},{"a","b"},{"ab","b"},{"ab","ba"}})test(p.first,p.second);}
        else if(family==2){for(int i=0;i<100;++i){string s=randomString(10);int l=rng()%10,len=1+rng()%(10-l);string t=s.substr(l,len);if(rng()%10<6){int j=rng()%t.size();t[j]=char('a'+(t[j]-'a'+1+rng()%2)%3);}test(s,t);}}
        else if(family==3||family==4){string s=randomString(10);for(int i=1;i<=10;++i)for(int j=1;j<=10;++j)test(family==3?s.substr(10-i):s.substr(0,i),family==3?s.substr(10-j):s.substr(0,j));}
        else if(family==5){test(string(99,'c')+"a",string(9,'c')+"b");test(string(99,'c')+"a",string(9,'c')+"a");}
        else if(family==6){test(string(599,'c')+"a",string(99,'c')+"b");string s=randomString(500);test(s,s.substr(125,250));}
        else if(family>=7&&family<=16){
            vector<string>words;vector<string>level={""};
            for(int len=1;len<=6;++len){vector<string>next;for(const auto&s:level)for(char c:string("abc"))next.push_back(s+c);words.insert(words.end(),next.begin(),next.end());level=move(next);}
            long long total=1LL*words.size()*words.size(),lo=total*(family-7)/10,hi=total*(family-6)/10;
            for(long long i=lo;i<hi;++i)test(words[i/words.size()],words[i%words.size()]);
        }else throw GraderError{"Unsupported problem 23 generator family"};
    }
};
