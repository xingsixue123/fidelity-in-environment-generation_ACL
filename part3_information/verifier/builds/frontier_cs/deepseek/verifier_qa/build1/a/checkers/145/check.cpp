#include <bits/stdc++.h>
using namespace std;
typedef unsigned long long ull;

static const char* TPL[12]={
"?   ?   ??? ",
"?? ??  ?   ?",
"? ? ?  ?   ?",
"? ? ?  ???? ",
"? ? ?  ?    ",
"?   ?  ?    ",
"            ",
"?  ?   ?????",
"? ?      ?  ",
"??   ? ? ?  ",
"? ?  ? ? ?  ",
"?  ? ??? ?  "
};

struct Scanner {
    string data; size_t pos=0; bool truncated=false;
    explicit Scanner(const string& path, size_t cap=4u*1024*1024){
        FILE* f=fopen(path.c_str(),"rb"); if(!f) return;
        fseek(f,0,SEEK_END); long sz=ftell(f); fseek(f,0,SEEK_SET);
        if(sz<0){fclose(f);return;}
        if((size_t)sz>cap){truncated=true; sz=(long)cap;}
        data.resize((size_t)sz); size_t rd=fread(data.data(),1,(size_t)sz,f); data.resize(rd); fclose(f);
    }
    void skip(){while(pos<data.size()&&isspace((unsigned char)data[pos]))pos++;}
    bool eof(){skip();return pos>=data.size();}
    bool nextInt(long long&v){
        skip(); if(pos>=data.size())return false; size_t i=pos; int sign=1;
        if(data[i]=='+'||data[i]=='-'){if(data[i]=='-')sign=-1;i++;}
        if(i>=data.size()||!isdigit((unsigned char)data[i]))return false;
        long long x=0;
        while(i<data.size()&&isdigit((unsigned char)data[i])){if(x>(LLONG_MAX-9)/10)return false;x=x*10+(data[i]-'0');i++;}
        v=sign*x;pos=i;return true;
    }
};

struct Key {
    ull lab;   // 14 entries * 3 bits
    ull misc;  // top 12 bits | hcur 12 bits <<12 | closed <<24
    bool operator==(Key const&o) const { return lab==o.lab && misc==o.misc; }
};
struct KeyHash {
    size_t operator()(Key const&k) const noexcept {
        ull x=k.lab + 0x9e3779b97f4a7c15ULL;
        x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL;
        x=(x^(x>>27))*0x94d049bb133111ebULL;
        x=x^(x>>31);
        ull y=k.misc + 0x9e3779b97f4a7c15ULL;
        y=(y^(y>>30))*0xbf58476d1ce4e5b9ULL;
        y=(y^(y>>27))*0x94d049bb133111ebULL;
        y=y^(y>>31);
        return (size_t)(x ^ (y + 0x9e3779b97f4a7c15ULL + (x<<6) + (x>>2)));
    }
};

struct Solver {
    array<array<int,12>,12> clue{};
    array<array<char,12>,12> hasClue{};
    array<array<signed char,12>,13> fH{}; // forced H[r][c]
    array<array<signed char,13>,12> fV{}; // forced V[r][c]
    vector<unordered_map<Key,unsigned char,KeyHash>> memo;
    long long totalStates=0;
    bool overflow=false;

    static ull encodeLabels(const array<int,14>& lab){
        ull v=0;
        for(int i=0;i<14;i++) v |= ((ull)(lab[i]&7))<<(3*i);
        return v;
    }
    static void decodeLabels(ull v, array<int,14>& lab){
        for(int i=0;i<14;i++) lab[i]=(int)((v>>(3*i))&7);
    }

    static bool nonCrossing(const array<int,14>& lab, int c){
        int ord[14], n=0;
        for(int j=12;j>=c;j--) ord[n++]=1+j;
        if(c>0) ord[n++]=0;
        for(int j=c-1;j>=0;j--) ord[n++]=1+j;
        // collect pairs in this order
        int pairs[7][2]; int pc=0;
        int seenPos[8]; for(int i=0;i<8;i++) seenPos[i]=-1;
        for(int k=0;k<n;k++){
            int p=ord[k], L=lab[p];
            if(!L) continue;
            if(seenPos[L]<0) seenPos[L]=k;
            else {
                if(pc<7){ pairs[pc][0]=seenPos[L]; pairs[pc][1]=k; pc++; }
            }
        }
        // labels should appear twice; if odd, invalid
        for(int L=1;L<=7;L++){
            int cnt=0; for(int k=0;k<n;k++) if(lab[ord[k]]==L) cnt++;
            if(cnt!=0 && cnt!=2) return false;
        }
        for(int i=0;i<pc;i++) for(int j=i+1;j<pc;j++){
            int a=pairs[i][0], b=pairs[i][1], cc=pairs[j][0], d=pairs[j][1];
            if((a<cc&&cc<b&&b<d)||(cc<a&&a<d&&d<b)) return false;
        }
        return true;
    }

    static void canonicalize(array<int,14>& lab){
        int mp[8]={0}; int nxt=1;
        for(int i=0;i<14;i++){
            int x=lab[i];
            if(x){
                if(!mp[x]) mp[x]=nxt++;
                lab[i]=mp[x];
            }
        }
    }

    // returns completion count from state at idx, capped at 6
    int dfs(int idx, const Key& key){
        if(overflow) return 0;
        if(idx==169){
            array<int,14> lab; decodeLabels(key.lab,lab);
            bool closed=(key.misc>>24)&1;
            if(!closed) return 0;
            for(int i=0;i<14;i++) if(lab[i]) return 0;
            return 1;
        }
        auto &mp=memo[idx];
        auto it=mp.find(key);
        if(it!=mp.end()) return it->second;
        if(++totalStates > 3000000){ overflow=true; return 0; }

        int r=idx/13, c=idx%13;
        array<int,14> lab; decodeLabels(key.lab,lab);
        int upLab = lab[1+c];
        int leftLab = (c>0)?lab[0]:0;
        int topmask=(int)(key.misc & 0xFFF);
        int hcur=(int)((key.misc>>12)&0xFFF);
        bool closed=(key.misc>>24)&1;
        int topBit=0;
        if(r>=1 && c<=11) topBit=(topmask>>c)&1;
        if(r>0 && fV[r-1][c]!=-1 && ((fV[r-1][c]!=0) != (upLab>0))) return 0;
        if(c>0 && fH[r][c-1]!=-1 && ((fH[r][c-1]!=0) != (leftLab>0))) return 0;

        int sum=0;
        int maxDown = (r<12)?1:0;
        int maxRight = (c<12)?1:0;
        array<int,14> nlab;
        for(int down=0;down<=maxDown;down++){
            for(int right=0;right<=maxRight;right++){
                int deg=(upLab>0)+(leftLab>0)+down+right;
                if(deg!=0 && deg!=2) continue;
                if(closed && deg!=0) continue;
                if(r<12 && fV[r][c]!=-1 && fV[r][c]!=down) continue;
                if(c<12 && fH[r][c]!=-1 && fH[r][c]!=right) continue;
                nlab=lab;
                nlab[0]=0;
                nlab[1+c]=0;
                bool nclosed=closed;
                int inc=(upLab>0)+(leftLab>0);
                bool bad=false;
                if(deg==2){
                    if(inc==0){
                        int mx=0; for(int i=0;i<14;i++) mx=max(mx,nlab[i]);
                        int nw=mx+1; if(nw>7){bad=true;}
                        else { nlab[0]=nw; nlab[1+c]=nw; }
                    } else if(inc==1){
                        int L = upLab?upLab:leftLab;
                        int incPos = upLab?(1+c):0;
                        int partner=-1;
                        for(int i=0;i<14;i++) if(i!=incPos && lab[i]==L){partner=i;break;}
                        if(partner<0){ bad=true; }
                        else {
                            if(down) nlab[1+c]=L;
                            if(right) nlab[0]=L;
                        }
                    } else {
                        // inc==2, both incoming selected; down=right=0
                        if(upLab==leftLab){
                            // closes cycle
                            if(closed){ bad=true; }
                            else {
                                for(int i=0;i<14;i++){
                                    if(i==0 || i==1+c) continue;
                                    if(lab[i]){ bad=true; break; }
                                }
                                if(!bad){ nclosed=true; }
                            }
                        } else {
                            int L1=upLab, L2=leftLab;
                            int p1=-1,p2=-1;
                            for(int i=0;i<14;i++){
                                if(i==1+c) continue;
                                if(lab[i]==L1){ p1=i; }
                            }
                            for(int i=0;i<14;i++){
                                if(i==0) continue;
                                if(lab[i]==L2){ p2=i; }
                            }
                            if(p1<0||p2<0){ bad=true; }
                            else { nlab[p2]=L1; }
                        }
                    }
                }
                if(bad) continue;
                canonicalize(nlab);
                int nc=(c<12)?c+1:0; if(!nonCrossing(nlab,nc)) continue;
                // cell check for cell (r-1,c)
                if(r>=1 && c<=11 && hasClue[r-1][c]){
                    int top=topBit;
                    int bottom=right;
                    int left=(upLab>0);
                    int rightEdge=(c+1<=12)?(lab[1+c+1]>0):0;
                    int s=top+bottom+left+rightEdge;
                    if(s!=clue[r-1][c]) continue;
                }
                // build next key
                int ntop=topmask;
                if(c<=11) ntop &= ~(1<<c);
                int nhcur=hcur;
                if(right) nhcur |= (1<<c);
                int ntop2=ntop, nhcur2=nhcur;
                if(c==12){ ntop2=nhcur; nhcur2=0; }
                Key nk; nk.lab=encodeLabels(nlab);
                nk.misc=(ull)(ntop2 & 0xFFF) | ((ull)(nhcur2 & 0xFFF)<<12) | ((ull)nclosed<<24);
                int val=dfs(idx+1,nk);
                sum+=val;
                if(sum>=6){ sum=6; // cap but continue? can break and memo 6
                    // However cap 6 is enough for scoring; break out
                    goto done;
                }
            }
        }
    done:
        if(sum>6) sum=6;
        mp.emplace(key,(unsigned char)sum);
        return sum;
    }

    // Returns false if a contradiction is found. Fills fH/fV with -1/0/1.
    bool propagate(){
        for(int r=0;r<13;r++) for(int c=0;c<12;c++) fH[r][c]=-1;
        for(int r=0;r<12;r++) for(int c=0;c<13;c++) fV[r][c]=-1;
        const int E=312;
        auto hid=[&](int r,int c){ return r*12+c; };
        auto vid=[&](int r,int c){ return 156+r*13+c; };
        vector<signed char> val(E,-1);
        vector<vector<int>> vinc(169);
        for(int r=0;r<13;r++) for(int c=0;c<12;c++){
            int e=hid(r,c);
            vinc[r*13+c].push_back(e);
            vinc[r*13+c+1].push_back(e);
        }
        for(int r=0;r<12;r++) for(int c=0;c<13;c++){
            int e=vid(r,c);
            vinc[r*13+c].push_back(e);
            vinc[(r+1)*13+c].push_back(e);
        }
        while(true){
            bool ch=false;
            // vertex pass
            for(int v=0;v<169;v++){
                int ss=0; vector<int> uu;
                for(int e:vinc[v]){ if(val[e]==1) ss++; else if(val[e]==-1) uu.push_back(e); }
                if(ss>2) return false;
                if(ss==1){
                    if(uu.empty()) return false;
                    if(uu.size()==1){ if(val[uu[0]]!=1){ val[uu[0]]=1; ch=true; } }
                } else if(ss==2){
                    for(int e:uu) if(val[e]!=0){ val[e]=0; ch=true; }
                }
            }
            // cell pass
            for(int r=0;r<12;r++) for(int c=0;c<12;c++) if(hasClue[r][c]){
                int es[4]={hid(r,c),hid(r+1,c),vid(r,c),vid(r,c+1)};
                int d=clue[r][c];
                int ss=0; vector<int> uu;
                for(int e:es){ if(val[e]==1) ss++; else if(val[e]==-1) uu.push_back(e); }
                if(ss>d || ss+(int)uu.size()<d) return false;
                if(ss==d){ for(int e:uu) if(val[e]!=0){ val[e]=0; ch=true; } }
                else if(ss+(int)uu.size()==d){ for(int e:uu) if(val[e]!=1){ val[e]=1; ch=true; } }
            }
            if(!ch) break;
        }
        for(int r=0;r<13;r++) for(int c=0;c<12;c++) fH[r][c]=val[hid(r,c)];
        for(int r=0;r<12;r++) for(int c=0;c<13;c++) fV[r][c]=val[vid(r,c)];
        return true;
    }

    int run(){
        if(!propagate()) return 0; // contradiction => no 2-factor, hence no loop
        memo.assign(169, {});
        totalStates=0; overflow=false;
        Key init; init.lab=0; init.misc=0;
        int c=dfs(0,init);
        if(overflow) return 0;
        return min(c,6);
    }
};

int main(int argc,char**argv){
    if(argc<3){printf("POINTS 0\n");return 0;}
    try{
        Scanner in(argv[1]);
        Scanner out(argv[2], 4u*1024*1024);
        if(out.truncated){printf("POINTS 0\n");return 0;}
        long long mode;
        if(!in.nextInt(mode)||(mode!=0&&mode!=1)){printf("POINTS 0\n");return 0;}
        vector<string> lines;
        {
            size_t start=0;
            for(size_t i=0;i<=out.data.size();i++){
                if(i==out.data.size()||out.data[i]=='\n'){
                    lines.push_back(out.data.substr(start,i-start));
                    start=i+1;
                }
            }
            if(!out.data.empty() && out.data.back()=='\n'){
                if(!lines.empty()&&lines.back().empty()) lines.pop_back();
            }
        }
        if(lines.size()<12){printf("POINTS 0\n");return 0;}
        for(size_t i=12;i<lines.size();i++){
            string t=lines[i];
            while(!t.empty()&&t.back()=='\r')t.pop_back();
            for(char ch:t) if(!isspace((unsigned char)ch)){printf("POINTS 0\n");return 0;}
        }
        Solver sol;
        int ones=0;
        for(int r=0;r<12;r++){
            string line=lines[r];
            if(!line.empty()&&line.back()=='\r') line.pop_back();
            auto allowed=[](char ch){ return ch==' '||(ch>='0'&&ch<='3'); };
            size_t a=0,b=line.size();
            while(a<b && !allowed(line[a])) a++;
            while(b>a && !allowed(line[b-1])) b--;
            string s=line.substr(a,b-a);
            if((int)s.size()!=12){printf("POINTS 0\n");return 0;}
            for(int c=0;c<12;c++){
                char ch=s[c];
                if(!allowed(ch)){printf("POINTS 0\n");return 0;}
                char t=TPL[r][c];
                if(t==' '){
                    if(ch!=' '){printf("POINTS 0\n");return 0;}
                } else {
                    if(ch<'0'||ch>'3'){printf("POINTS 0\n");return 0;}
                    int d=ch-'0';
                    if(mode==1 && d==0){printf("POINTS 0\n");return 0;}
                    sol.hasClue[r][c]=1; sol.clue[r][c]=d;
                    if(d==1) ones++;
                }
            }
        }
        int c=sol.run();
        if(c>6)c=6;
        double u=(double)ones/56.0;
        double L;
        if(c==0) L=0;
        else if(c>=6) L=1.0+9.0*u;
        else if(c==5) L=10.0+10.0*u;
        else if(c==4) L=20.0+10.0*u;
        else if(c==3) L=30.0+10.0*u;
        else if(c==2) L=40.0+10.0*u;
        else L=50.0+50.0*u;
        double P;
        if(c==1){
            double E=56.0*(1.0-u);
            if(E==0) P=100.0;
            else if(L<=60.0) P=L;
            else { double a=44.8; double rr=a/E; P=60.0+log(rr); if(P>100.0)P=100.0; }
        } else P=L;
        if(!std::isfinite(P))P=0;
        if(P<0)P=0;
        if(P>100)P=100;
        printf("POINTS %.6f\n",P);
    }catch(...){printf("POINTS 0\n");}
    return 0;
}
