#include "../common.hpp"
struct Base{int fuel,missiles,def,value,hits=0;bool dead=false;};
struct Fighter{int r,c,G,C,fuel=0,missiles=0;bool moved=false;};
static bool parseint(string_view s,int& v){if(s.empty())return false;auto a=s.data(),b=a+s.size();auto z=from_chars(a,b,v);return z.ec==errc()&&z.ptr==b;}
int main(int argc,char**argv){try{if(argc!=4)throw 1;Reader in(argv[1],2000000),out(argv[2],100000000);int n,m;if(!in.num(n)||!in.num(m)||n<1||m<1)throw 1;vector<string> g(n);for(string &row:g)if(!in.token(row))throw 1;vector<int> blue(n*m,-1),red(n*m,-1);vector<Base> bb,rb;
 for(int side=0;side<2;side++){int count;if(!in.num(count))throw 1;for(int i=0,r,c,fu,mi,d,v;i<count;i++){if(!in.num(r)||!in.num(c)||!in.num(fu)||!in.num(mi)||!in.num(d)||!in.num(v))throw 1;Base z{fu,mi,d,v};if(side==0){blue[r*m+c]=bb.size();bb.push_back(z);}else{red[r*m+c]=rb.size();rb.push_back(z);}}}
 int k;if(!in.num(k)||k<1||k>10)throw 1;vector<Fighter> f(k);for(auto &z:f)if(!in.num(z.r)||!in.num(z.c)||!in.num(z.G)||!in.num(z.C))throw 1;
 long long W=0,V=0;for(auto z:rb)W+=z.value;int frame=0;const int dr[]={-1,1,0,0},dc[]={0,0,-1,1};
 size_t p=0;while(p<out.s.size()&&frame<15000){size_t e=out.s.find('\n',p);if(e==string::npos)e=out.s.size();string_view line(out.s.data()+p,e-p);p=e<out.s.size()?e+1:e;while(!line.empty()&&(line.back()=='\r'||line.back()==' '||line.back()=='\t'))line.remove_suffix(1);size_t j=0;vector<string_view> tok;while(j<line.size()){while(j<line.size()&&(line[j]==' '||line[j]=='\t'||line[j]=='\r'))j++;if(j==line.size())break;size_t z=j;while(j<line.size()&&line[j]!=' '&&line[j]!='\t'&&line[j]!='\r')j++;tok.push_back(line.substr(z,j-z));if(tok.size()>5)break;}
  if(tok.size()==1&&tok[0]=="OK"){frame++;for(auto &z:f)z.moved=false;continue;}
  if(tok.size()<3||tok.size()>4)continue;int id,t;if(!parseint(tok[1],id)||id<0||id>=k||!parseint(tok[2],t))continue;Fighter &z=f[id];
  if(tok[0]=="move"&&tok.size()==3){if(t<0||t>3||z.moved||z.fuel<=0)continue;int nr=z.r+dr[t],nc=z.c+dc[t];if(nr<0||nr>=n||nc<0||nc>=m)continue;int rid=red[nr*m+nc];if(rid>=0&&!rb[rid].dead)continue;z.r=nr;z.c=nc;z.fuel--;z.moved=true;}
  else if(tok[0]=="fuel"&&tok.size()==3){if(t<0)continue;int bi=blue[z.r*m+z.c];if(bi<0)continue;int amt=min({t,bb[bi].fuel,z.G-z.fuel});if(amt>0){z.fuel+=amt;bb[bi].fuel-=amt;}}
  else if(tok[0]=="missile"&&tok.size()==3){if(t<0)continue;int bi=blue[z.r*m+z.c];if(bi<0)continue;int amt=min({t,bb[bi].missiles,z.C-z.missiles});if(amt>0){z.missiles+=amt;bb[bi].missiles-=amt;}}
  else if(tok[0]=="attack"&&tok.size()==4){int cnt;if(t<0||t>3||!parseint(tok[3],cnt)||cnt<0||cnt>z.missiles)continue;int nr=z.r+dr[t],nc=z.c+dc[t];if(nr<0||nr>=n||nc<0||nc>=m)continue;int rid=red[nr*m+nc];if(rid<0||rb[rid].dead)continue;z.missiles-=cnt;Base &target=rb[rid];target.hits+=cnt;if(target.hits>=target.def){target.dead=true;V+=target.value;}}
 }
 double low=W>0?100.0*V/W:0;points(low<=60?low:min(100.0,60+log(V/(0.6*W))));
 }catch(...){points(0);}}
