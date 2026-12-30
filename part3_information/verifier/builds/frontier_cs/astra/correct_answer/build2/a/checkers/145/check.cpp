#include "../common.hpp"
#include "loop_counter.hpp"
static const vector<string> pattern={
"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ",
"? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????",
"? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
int main(int argc,char**argv){return run_checker(argc,argv,[](char**a){
    Reader in(a[1]);int mode=in.integer(0,1);auto rows=lines(read_file(a[2],1024));require(rows.size()==12);int ones=0;
    for(int r=0;r<12;++r){require(rows[r].size()==12);for(int c=0;c<12;++c){char ch=rows[r][c];if(pattern[r][c]==' ')require(ch==' ');else{require(ch>='0'+mode&&ch<='3');ones+=ch=='1';}}}
    vector<int>clues(144,-1);for(int r=0;r<12;++r)for(int c=0;c<12;++c)if(pattern[r][c]=='?')clues[r*12+c]=rows[r][c]-'0';
    int count=count_loops(12,12,clues);
    double u=ones/56.0;if(count==0)return 0.0;if(count==6)return 1+9*u;if(count>=2)return (6-count)*10+10*u;
    double E=56-ones;return minimizing(E,44.8,50+50*u);
});}
