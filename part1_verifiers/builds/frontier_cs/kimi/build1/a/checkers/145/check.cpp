#include <bits/stdc++.h>
using namespace std;

static const vector<string> shape = {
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

static constexpr uint64_t EMPTY=~0ULL;
static inline int get_plug(uint64_t s,int at){return (s>>(3*at))&7;}
static inline uint64_t set_plug(uint64_t s,int at,int value){s&=~(uint64_t(7)<<(3*at));return s|(uint64_t(value)<<(3*at));}
static inline uint16_t horizontal(uint64_t s){return (s>>42)&4095;}
static inline bool finished(uint64_t s){return (s>>54)&1;}
static inline uint64_t make_state(uint64_t plugs,uint16_t h,bool done){return plugs|(uint64_t(h)<<42)|(uint64_t(done)<<54);}
static uint64_t canonical(uint64_t s){
    int rename[8]={},next=1;
    for(int at=0;at<14;++at){int old=get_plug(s,at);if(old){if(!rename[old])rename[old]=next++;s=set_plug(s,at,rename[old]);}}
    return s;
}
static inline uint64_t hash_key(uint64_t x){x^=x>>30;x*=0xbf58476d1ce4e5b9ULL;x^=x>>27;x*=0x94d049bb133111ebULL;return x^(x>>31);}
struct FlatMap {
    vector<uint64_t> keys;
    vector<uint8_t> values;
    size_t used=0,mask=0;
    void reserve(size_t expected){
        size_t cap=16;while(cap*17<(expected+1)*20)cap<<=1;
        if(cap<=keys.size())return;
        vector<uint64_t> old_keys=move(keys);vector<uint8_t> old_values=move(values);
        keys.assign(cap,EMPTY);values.assign(cap,0);mask=cap-1;used=0;
        for(size_t i=0;i<old_keys.size();++i)if(old_keys[i]!=EMPTY)add(old_keys[i],old_values[i]);
    }
    void add(uint64_t key,int ways){
        if((used+1)*20>=keys.size()*17)reserve(used*2+16);
        size_t at=hash_key(key)&mask;
        while(keys[at]!=EMPTY&&keys[at]!=key)at=(at+1)&mask;
        if(keys[at]==EMPTY){keys[at]=key;values[at]=ways;++used;}
        else values[at]=min(6,int(values[at])+ways);
    }
    void clear(){fill(keys.begin(),keys.end(),EMPTY);fill(values.begin(),values.end(),0);used=0;}
};
static int count_loops_complete(const vector<string> &puzzle) {
    FlatMap states,next;states.reserve(8192);states.add(0,1);
    for(int r=0;r<=12;++r){
        next.clear();next.reserve(states.used+16);
        for(size_t state_index=0;state_index<states.keys.size();++state_index){
            uint64_t base=states.keys[state_index];if(base==EMPTY)continue;
            int ways=states.values[state_index];
            uint32_t top_free=r==0?4095:0,top_remaining=top_free;
            bool top_done=false;
            while(!top_done){
            uint16_t top_extra=top_remaining;
            top_done=top_remaining==0;top_remaining=(top_remaining-1)&top_free;
            uint64_t key=make_state(base&((1ULL<<42)-1),horizontal(base)|top_extra,finished(base));
            if(finished(base)&&top_extra)continue;
            uint64_t plugs=key&((1ULL<<42)-1);
            uint16_t top_horizontal=horizontal(key),down_mask=0;
            bool valid=true,done=finished(key);
            for(int c=0;c<=12&&valid;++c){
                int top=get_plug(plugs,c),left=get_plug(plugs,13);
                int right=c<12?((top_horizontal>>c)&1):0;
                int sum=!!top+!!left+right;
                if(sum==3){valid=false;break;}
                int down=sum==1;
                if(done&&(top||left||right||down)){valid=false;break;}
                if(down)down_mask|=uint16_t(1u<<c);
                plugs=set_plug(set_plug(plugs,c,0),13,0);
                if(!done){
                    if(top&&left){
                        if(top==left){if(plugs){valid=false;break;}done=1;}
                        else for(int at=0;at<14;++at)if(get_plug(plugs,at)==left)plugs=set_plug(plugs,at,top);
                    }else if(top||left){
                        int label=top?top:left;
                        if(right)plugs=set_plug(plugs,13,label);
                        if(down)plugs=set_plug(plugs,c,label);
                    }else if(right&&down){
                        int used[8]={};for(int at=0;at<14;++at)used[get_plug(plugs,at)]=1;
                        int label=1;while(label<8&&used[label])++label;
                        if(label==8){valid=false;break;}
                        plugs=set_plug(plugs,13,label);plugs=set_plug(plugs,c,label);
                    }
                }
            }
            if(!valid)continue;
            plugs=canonical(plugs);
            uint16_t fixed=0,fixed_values=0,free_mask=0;
            if(r<12){
                for(int c=0;c<12;++c){
                    int top=(top_horizontal>>c)&1;
                    int left=(down_mask>>c)&1,right=(down_mask>>(c+1))&1;
                    if(shape[r][c]==' ')free_mask|=uint16_t(1u<<c);
                    else{
                        int bottom=(puzzle[r][c]-'0')-top-left-right;
                        if(bottom<0||bottom>1){valid=false;break;}
                        fixed|=uint16_t(1u<<c);if(bottom)fixed_values|=uint16_t(1u<<c);
                    }
                }
            }else fixed=4095;
            if(!valid)continue;
            if(done&&free_mask){fixed|=free_mask;free_mask=0;}
            uint32_t remaining=free_mask;bool sub_done=false;
            while(!sub_done){
                uint16_t extra=remaining;sub_done=remaining==0;remaining=(remaining-1)&free_mask;
                next.add(make_state(plugs,fixed_values|extra,done),ways);
            }
            }
        }
        swap(states,next);
    }
    int answer=0;
    for(size_t i=0;i<states.keys.size();++i)if(states.keys[i]!=EMPTY){
        uint64_t key=states.keys[i];if(finished(key)&&!(key&((1ULL<<42)-1))&&!horizontal(key))answer=min(6,answer+states.values[i]);
    }
    return answer;
}

int main(int argc,char **argv){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    try{
        if(argc<3){cout<<"POINTS 0\n";return 0;}
        ifstream in(argv[1]);int mode;if(!(in>>mode)||(mode!=0&&mode!=1))throw 1;
        ifstream out(argv[2],ios::binary);vector<string> p;string line;
        while(getline(out,line)){if(!line.empty()&&line.back()=='\r')line.pop_back();p.push_back(line);}
        if(p.size()!=12){cout<<"POINTS 0\n";return 0;}
        int ones=0;
        for(int r=0;r<12;++r){
            if(p[r].size()!=12){cout<<"POINTS 0\n";return 0;}
            for(int c=0;c<12;++c){
                if(shape[r][c]==' '){if(p[r][c]!=' '){cout<<"POINTS 0\n";return 0;}}
                else if(p[r][c]<'0'+mode||p[r][c]>'3'){cout<<"POINTS 0\n";return 0;}
                else ones+=p[r][c]=='1';
            }
        }
        int solutions=count_loops_complete(p);
        double u=double(ones)/56,L;
        if(solutions==0){cout<<"POINTS 0\n";return 0;}
        if(solutions>=6)L=1+9*u;
        else if(solutions==5)L=10+10*u;
        else if(solutions==4)L=20+10*u;
        else if(solutions==3)L=30+10*u;
        else if(solutions==2)L=40+10*u;
        else L=50+50*u;
        double points=L;
        if(solutions==1){int E=56-ones;if(E==0)points=100;else if(L>60)points=min(100.0,60.0+log(44.8/E));}
        cout<<fixed<<setprecision(10)<<"POINTS "<<points<<'\n';
    }catch(...){cout<<"POINTS 0\n";}
}
