#include "common.h"
#include "loops.h"
const vector<string> shape={
    "?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ",
    "? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????",
    "? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a)->long double{
    Reader in(a[1]),out(a[2],170);int task=in.integer(0,1),ones=0;vector<int> clues(144,-1);
    for(int r=0;r<12;r++){
        string s;require(out.line(s,13)&&s.size()==12);
        for(int c=0;c<12;c++)if(shape[r][c]==' '){require(s[c]==' ');}else{require(s[c]>='0'+task&&s[c]<='3');clues[12*r+c]=s[c]-'0';ones+=s[c]=='1';}
    }
    require(out.get()==EOF);
    vector<pair<int,int>> ends;vector<vector<int>> vertex(169);vector<array<int,4>> cell(144);
    int H[13][12],V[12][13];
    auto edge=[&](int u,int v){int id=ends.size();ends.emplace_back(u,v);vertex[u].push_back(id);vertex[v].push_back(id);return id;};
    for(int r=0;r<=12;r++)for(int c=0;c<12;c++)H[r][c]=edge(13*r+c,13*r+c+1);
    for(int r=0;r<12;r++)for(int c=0;c<=12;c++)V[r][c]=edge(13*r+c,13*(r+1)+c);
    for(int r=0;r<12;r++)for(int c=0;c<12;c++)cell[12*r+c]={H[r][c],H[r+1][c],V[r][c],V[r][c+1]};
    int count=count_loops(ends,vertex,cell,clues);
    long double u=ones/56.L;
    if(count==0)return 0;
    if(count>=6)return 1+9*u;
    if(count>=2)return 60-10*count+10*u;
    long double low=50+50*u;return minimize_score(56-ones,44.8L,low);
});}
