#pragma once
// The original generator was not included with the input bundle. This is an
// explicit reconstruction of the owner's family descriptions, not a claim of
// byte-for-byte compatibility. See DECISIONS.md before deploying this checker.
template<class Visit> void generate_cases(uint32_t tid,Visit visit) {
    int family=tid%100;mt19937 rng(tid/100);
    auto random_string=[&](int n){string s;while(n--)s+=char('a'+rng()%3);return s;};
    auto emit=[&](const string &s,const string &t){visit(s+"S"+t,s.find(t)!=string::npos);};
    if(family==1){emit("a","a");emit("a","b");emit("abc","b");emit("abc","ac");}
    else if(family==2){for(int i=0;i<100;++i){string s=random_string(10);int l=rng()%10,len=1+rng()%(10-l);string t=s.substr(l,len);if(rng()%10<6){int p=rng()%t.size();t[p]=char('a'+(t[p]-'a'+1+rng()%2)%3);}emit(s,t);}}
    else if(family==3||family==4){
        // Half are true prefixes/suffixes; the rest are longer strings or near misses.
        for(int i=0;i<100;++i){string s=random_string(10),t;int len=1+rng()%10;
            t=family==3?s.substr(10-len):s.substr(0,len);
            if(i%2){if(i%4==1)t=family==3?random_string(1+rng()%90)+s:s+random_string(1+rng()%90);else t[rng()%t.size()]=char('a'+rng()%3);}
            emit(s,t);
        }
    } else if(family==5){emit(string(99,'c')+"a",string(9,'c')+"b");emit(string(99,'c')+"a",string(9,'c')+"a");}
    else if(family==6){emit(string(599,'c')+"a",string(99,'c')+"b");string s=random_string(500);emit(s,s.substr(125,250));}
    else if(family>=7&&family<=16){
        vector<string>words;vector<string>level={""};
        for(int len=1;len<=6;++len){vector<string>next;for(const auto &s:level)for(char c:string("abc"))next.push_back(s+c);words.insert(words.end(),next.begin(),next.end());level.swap(next);}
        uint64_t total=words.size()*words.size(),begin=total*(family-7)/10,end=total*(family-6)/10;
        for(uint64_t k=begin;k<end;++k)emit(words[k/words.size()],words[k%words.size()]);
    } else throw GraderError{"problem 23: unknown Tid family (original generator unavailable)"};
}
