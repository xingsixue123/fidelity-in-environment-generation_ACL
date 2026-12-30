#include <bits/stdc++.h>
#include "solver.hpp"
using namespace std;

static const char* TMPL[12] = {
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

int main(int argc,char**argv){
    if(argc<3){ printf("POINTS 0\n"); return 0; }
    ifstream fin(argv[1]); ifstream fo(argv[2], ios::binary);
    { fo.seekg(0, ios::end); long long fsz=(long long)fo.tellg(); fo.seekg(0); if(fsz<0||fsz>1000000){ printf("POINTS 0\n"); return 0; } }
    long long allowed;
    if(!(fin>>allowed) || (allowed!=0 && allowed!=1)){ printf("POINTS 0\n"); return 0; }
    vector<string> lines; string line;
    while(fo && (int)lines.size()<=20){ if(!std::getline(fo,line)) break; if(!line.empty()&&line.back()=='\r') line.pop_back(); lines.push_back(line); }
    while(!lines.empty() && lines.back().empty()) lines.pop_back();
    if((int)lines.size()!=12){ printf("POINTS 0\n"); return 0; }
    vector<string> out(12);
    for(int i=0;i<12;i++){
        string s=lines[i];
        if((int)s.size()>12){ printf("POINTS 0\n"); return 0; }
        while((int)s.size()<12) s.push_back(' ');
        out[i]=s;
    }
    vector<int> clue(144,-1);
    int ones=0, clues=0;
    for(int i=0;i<12;i++){
        for(int j=0;j<12;j++){
            char t=TMPL[i][j];
            char o=out[i][j];
            if(t==' '){
                if(o!=' '){ printf("POINTS 0\n"); return 0; }
            } else {
                if(o<'0'||o>'9'){ printf("POINTS 0\n"); return 0; }
                int d=o-'0';
                if(d<0||d>3){ printf("POINTS 0\n"); return 0; }
                if(allowed==1 && d<1){ printf("POINTS 0\n"); return 0; }
                clue[i*12+j]=d;
                clues++;
                if(d==1) ones++;
            }
        }
    }
    if(clues!=56){ printf("POINTS 0\n"); return 0; }
    double u = (double)ones/56.0;

    LoopSolver ls(12,12);
    ls.finishSetup();
    ls.setClues(clue);
    long long c = ls.count(6, 4000000LL);

    double P;
    if(c==0){ P=0; }
    else if(c>=6){ P=1.0+9.0*u; }
    else if(c==5){ P=10.0+10.0*u; }
    else if(c==4){ P=20.0+10.0*u; }
    else if(c==3){ P=30.0+10.0*u; }
    else if(c==2){ P=40.0+10.0*u; }
    else { // c==1
        double L=50.0+50.0*u;
        double E=56.0*(1.0-u);
        if(E<=0.0){ P=100.0; }
        else if(L<=60.0){ P=L; }
        else {
            double A=44.8;
            double r=A/E;
            P=min(100.0,60.0+log(r));
        }
    }
    if(P<0) P=0;
    if(P>100) P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
