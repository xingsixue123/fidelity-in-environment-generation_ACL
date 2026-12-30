#include "../common.hpp"
static constexpr int E=312;
struct Constraint{int a[4],n,target,kind;};
struct Solver{
 vector<Constraint> cs;array<array<int,2>,E> ends;array<int,12> clue{};int found=0;long long nodes=0;chrono::steady_clock::time_point start;
 Solver(const vector<string>& g){
  auto H=[](int r,int c){return r*12+c;};auto V=[](int r,int c){return 156+r*13+c;};
  for(int r=0;r<13;r++)for(int c=0;c<12;c++)ends[H(r,c)]={r*13+c,r*13+c+1};
  for(int r=0;r<12;r++)for(int c=0;c<13;c++)ends[V(r,c)]={r*13+c,(r+1)*13+c};
  for(int r=0;r<12;r++)for(int c=0;c<12;c++)if(g[r][c]!=' '){cs.push_back({{H(r,c),H(r+1,c),V(r,c),V(r,c+1)},4,g[r][c]-'0',0});}
  for(int r=0;r<13;r++)for(int c=0;c<13;c++){Constraint z{{},0,0,1};if(c)z.a[z.n++]=H(r,c-1);if(c<12)z.a[z.n++]=H(r,c);if(r)z.a[z.n++]=V(r-1,c);if(r<12)z.a[z.n++]=V(r,c);cs.push_back(z);}
  start=chrono::steady_clock::now();
 }
 bool propagate(array<int8_t,E>& a){
  bool changed=true;while(changed){changed=false;
   for(auto &z:cs){int ones=0,unk=0;for(int i=0;i<z.n;i++){int v=a[z.a[i]];ones+=v==1;unk+=v==-1;}int force=-1;
    if(z.kind==0){if(ones>z.target||ones+unk<z.target)return false;if(unk){if(ones==z.target)force=0;else if(ones+unk==z.target)force=1;}}
    else{if(ones>2||ones==1&&unk==0)return false;if(unk){if(ones==2||ones==0&&unk==1)force=0;else if(ones==1&&unk==1)force=1;}}
    if(force>=0)for(int i=0;i<z.n;i++)if(a[z.a[i]]==-1){a[z.a[i]]=force;changed=true;}
   }
  }
  int p[169];iota(p,p+169,0);auto root=[&](int x){while(p[x]!=x)x=p[x]=p[p[x]];return x;};int cycle=0,cyroot=-1;
  for(int i=0;i<E;i++)if(a[i]==1){int u=root(ends[i][0]),v=root(ends[i][1]);if(u==v){cycle++;cyroot=u;}else p[u]=v;}
  if(cycle>1)return false;
  if(cycle==1){cyroot=root(cyroot);for(int i=0;i<E;i++)if(a[i]==1&&root(ends[i][0])!=cyroot)return false;for(auto &v:a)if(v==-1)v=0;
   for(auto &z:cs){int ones=0;for(int i=0;i<z.n;i++)ones+=a[z.a[i]]==1;if(z.kind==0&&ones!=z.target||z.kind==1&&ones!=0&&ones!=2)return false;}
  }else{
   int reach[169];iota(reach,reach+169,0);auto rr=[&](int x){while(reach[x]!=x)x=reach[x]=reach[reach[x]];return x;};
   for(int i=0;i<E;i++)if(a[i]!=0){int u=rr(ends[i][0]),v=rr(ends[i][1]);reach[u]=v;}
   int required=-1;for(int i=0;i<E;i++)if(a[i]==1){int r=rr(ends[i][0]);if(required<0)required=r;else if(required!=r)return false;}
   bool feasible[169];fill(feasible,feasible+169,true);if(required>=0)for(int i=0;i<169;i++)feasible[i]=i==required;
   for(auto &z:cs)if(z.kind==0&&z.target>0){bool allowed[169]={};for(int j=0;j<z.n;j++)if(a[z.a[j]]!=0)allowed[rr(ends[z.a[j]][0])]=true;bool any=false;for(int i=0;i<169;i++){feasible[i]&=allowed[i];any|=feasible[i];}if(!any)return false;}
  }
  return true;
 }
 void dfs(array<int8_t,E> a){if(found>=6)return;if((++nodes&4095)==0&&chrono::duration<double>(chrono::steady_clock::now()-start).count()>8.0)throw runtime_error("count timeout");if(!propagate(a))return;
  int choose=-1,best=-100000;for(int i=0;i<E;i++)if(a[i]==-1){int score=0;for(auto &z:cs)for(int j=0;j<z.n;j++)if(z.a[j]==i){if(z.kind==0){int unk=0,ones=0;for(int k=0;k<z.n;k++){unk+=a[z.a[k]]==-1;ones+=a[z.a[k]]==1;}score+=100/(unk+1)+(ones?10:0);}else{int ones=0;for(int k=0;k<z.n;k++)ones+=a[z.a[k]]==1;score+=ones?25:0;}}if(score>best){best=score;choose=i;}}
  if(choose<0){bool any=false;for(int8_t v:a)any|=v==1;if(any)found++;return;}
  a[choose]=0;dfs(a);if(found>=6)return;a[choose]=1;dfs(a);
 }
};
int main(int argc,char**argv){try{if(argc!=4)throw 1;Reader in(argv[1],100),out(argv[2],10000);int task;if(!in.num(task)||task<0||task>1)throw 1;
 vector<string> templ={"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ","? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????","? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
 vector<string> g;size_t p=0;while(p<out.s.size()){size_t e=out.s.find('\n',p);if(e==string::npos)e=out.s.size();string row=out.s.substr(p,e-p);p=e<out.s.size()?e+1:e;if(!row.empty()&&row.back()=='\r')row.pop_back();g.push_back(row);}if(g.size()!=12)throw 1;int ones=0;for(int r=0;r<12;r++){if(g[r].size()!=12)throw 1;for(int c=0;c<12;c++){char ch=g[r][c];if(templ[r][c]=='?'){if(ch<'0'+task||ch>'3')throw 1;ones+=ch=='1';}else if(ch!=' ')throw 1;}}
 Solver sol(g);array<int8_t,E>a;a.fill(-1);sol.dfs(a);int count=sol.found;double u=ones/56.0,L;if(count==0)L=0;else if(count>=6)L=1+9*u;else if(count==5)L=10+10*u;else if(count==4)L=20+10*u;else if(count==3)L=30+10*u;else if(count==2)L=40+10*u;else{L=50+50*u;double deficit=56-ones;if(deficit==0)L=100;else if(L>60)L=min(100.0,60+log(44.8/deficit));}points(L);
 }catch(...){points(0);}}
