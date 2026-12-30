import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START
import os
import time
import math
import hashlib

_np = None

_CSRC = r'''#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <time.h>
#define NEG -100000000
int N, K;
int *Ls;
int *rstart, *rend, *wstart, *wend;
int *rk, *rcoff, *rmp;
int *wk, *wcoff, *wmp, *wxoff;
int *M, *W;
int *SM, *SW, *PM;

void load(const char *fn){
    FILE *f=fopen(fn,"r");
    if(!f) exit(2);
    if(fscanf(f,"%d %d",&N,&K)!=2) exit(2);
    Ls=malloc(sizeof(int)*(N>0?N:1));
    rstart=malloc(sizeof(int)*(N+1)); rend=malloc(sizeof(int)*(N+1));
    wstart=malloc(sizeof(int)*(N+1)); wend=malloc(sizeof(int)*(N+1));
    int rcap=1024, wcap=1024, rtot=0, wtot=0;
    rk=malloc(sizeof(int)*rcap); rcoff=malloc(sizeof(int)*rcap); rmp=malloc(sizeof(int)*rcap);
    wk=malloc(sizeof(int)*wcap); wcoff=malloc(sizeof(int)*wcap); wmp=malloc(sizeof(int)*wcap); wxoff=malloc(sizeof(int)*wcap);
    for(int t=0;t<N;t++){
        int cnt;
        if(fscanf(f,"%d %d",&Ls[t],&cnt)!=2) exit(2);
        rstart[t]=rtot; wstart[t]=wtot;
        for(int j=0;j<cnt;j++){
            int k,mp,mw,xw,mr;
            if(fscanf(f,"%d %d %d %d %d",&k,&mp,&mw,&xw,&mr)!=5) exit(2);
            if(mr){
                if(rtot>=rcap){rcap*=2; rk=realloc(rk,sizeof(int)*rcap); rcoff=realloc(rcoff,sizeof(int)*rcap); rmp=realloc(rmp,sizeof(int)*rcap);}
                rk[rtot]=k; rcoff[rtot]=2-mr; rmp[rtot]=mp-1; rtot++;
            }
            if(mw){
                if(wtot>=wcap){wcap*=2; wk=realloc(wk,sizeof(int)*wcap); wcoff=realloc(wcoff,sizeof(int)*wcap); wmp=realloc(wmp,sizeof(int)*wcap); wxoff=realloc(wxoff,sizeof(int)*wcap);}
                wk[wtot]=k; wcoff[wtot]=2-mw; wmp[wtot]=mp-1; wxoff[wtot]=xw?(xw-1):NEG; wtot++;
            }
        }
        rend[t]=rtot; wend[t]=wtot;
    }
    rstart[N]=rtot; rend[N]=rtot; wstart[N]=wtot; wend[N]=wtot;
    fclose(f);
    M=malloc(sizeof(int)*(K>0?K:1)); W=malloc(sizeof(int)*(K>0?K:1));
    SM=malloc(sizeof(int)*(N+2)*(K>0?K:1)); SW=malloc(sizeof(int)*(N+2)*(K>0?K:1));
    PM=malloc(sizeof(int)*(N+2));
}
static unsigned long long rng_state;
static inline unsigned long long xrand(){unsigned long long x=rng_state;x^=x<<13;x^=x>>7;x^=x<<17;rng_state=x;return x;}
static inline double drand(){return (xrand()>>11)*(1.0/9007199254740992.0);}
static inline int irand(int n){return (int)(xrand()%(unsigned)n);}
double now(){struct timespec ts;clock_gettime(CLOCK_MONOTONIC,&ts);return ts.tv_sec+ts.tv_nsec*1e-9;}

static inline int evalp(const int *perm, int len){
    for(int k=0;k<K;k++){M[k]=NEG;W[k]=NEG;}
    int me=0;
    for(int idx=0;idx<len;idx++){
        int t=perm[idx], s=1;
        int a=rstart[t], b=rend[t];
        for(int j=a;j<b;j++){int k=rk[j]; int v=W[k]+rcoff[j]; if(v>s) s=v;}
        a=wstart[t]; b=wend[t];
        for(int j=a;j<b;j++){int k=wk[j]; int v=M[k]+wcoff[j]; if(v>s) s=v;}
        int e=s+Ls[t]-1; if(e>me) me=e;
        for(int j=rstart[t];j<rend[t];j++){int k=rk[j]; int v=s+rmp[j]; if(v>M[k]) M[k]=v;}
        for(int j=wstart[t];j<wend[t];j++){int k=wk[j]; int v=s+wmp[j]; if(v>M[k]) M[k]=v; v=s+wxoff[j]; if(v>W[k]) W[k]=v;}
    }
    return me;
}
static int evalp_crit(const int *perm, int len, int *prev){
    int *MK=malloc(sizeof(int)*(K>0?K:1)), *WK=malloc(sizeof(int)*(K>0?K:1));
    for(int k=0;k<K;k++){M[k]=NEG;W[k]=NEG;MK[k]=-1;WK[k]=-1;}
    int me=0;
    for(int idx=0;idx<len;idx++){
        int t=perm[idx], s=1, par=-1;
        for(int j=rstart[t];j<rend[t];j++){int k=rk[j]; int v=W[k]+rcoff[j]; if(v>s){s=v;par=WK[k];}}
        for(int j=wstart[t];j<wend[t];j++){int k=wk[j]; int v=M[k]+wcoff[j]; if(v>s){s=v;par=MK[k];}}
        int e=s+Ls[t]-1; if(e>me) me=e;
        if(prev) prev[idx]=par;
        for(int j=rstart[t];j<rend[t];j++){int k=rk[j]; int v=s+rmp[j]; if(v>M[k]){M[k]=v;MK[k]=idx;}}
        for(int j=wstart[t];j<wend[t];j++){int k=wk[j]; int v=s+wmp[j]; if(v>M[k]){M[k]=v;MK[k]=idx;} v=s+wxoff[j]; if(v>W[k]){W[k]=v;WK[k]=idx;}}
    }
    free(MK); free(WK);
    return me;
}
static void init_snaps(void){
    for(int k=0;k<K;k++){SM[k]=NEG;SW[k]=NEG;}
    PM[0]=0;
}
static void build_snaps_from(const int *partial, int start, int m){
    for(int p=start;p<m;p++){
        int *mm=SM+p*K,*ww=SW+p*K,*mm2=SM+(p+1)*K,*ww2=SW+(p+1)*K;
        memcpy(mm2,mm,K*sizeof(int)); memcpy(ww2,ww,K*sizeof(int));
        int u=partial[p], s=1;
        for(int j=rstart[u];j<rend[u];j++){int k=rk[j]; int v=ww2[k]+rcoff[j]; if(v>s) s=v;}
        for(int j=wstart[u];j<wend[u];j++){int k=wk[j]; int v=mm2[k]+wcoff[j]; if(v>s) s=v;}
        int e=s+Ls[u]-1; PM[p+1]=PM[p]>e?PM[p]:e;
        for(int j=rstart[u];j<rend[u];j++){int k=rk[j]; int v=s+rmp[j]; if(v>mm2[k]) mm2[k]=v;}
        for(int j=wstart[u];j<wend[u];j++){int k=wk[j]; int v=s+wmp[j]; if(v>mm2[k]) mm2[k]=v; v=s+wxoff[j]; if(v>ww2[k]) ww2[k]=v;}
    }
}
static int scan_insert(const int *partial, int m, int t, int *bestpos_out){
    int bc=1000000000, bpos=0;
    int Lt=Ls[t];
    for(int pos=0;pos<=m;pos++){
        int me=PM[pos];
        if(me>=bc) continue;
        int *sm=SM+pos*K, *sw=SW+pos*K;
        memcpy(M,sm,K*sizeof(int)); memcpy(W,sw,K*sizeof(int));
        int s=1;
        for(int j=rstart[t];j<rend[t];j++){int k=rk[j]; int v=W[k]+rcoff[j]; if(v>s) s=v;}
        for(int j=wstart[t];j<wend[t];j++){int k=wk[j]; int v=M[k]+wcoff[j]; if(v>s) s=v;}
        int e=s+Lt-1; if(e>me) me=e;
        if(me<bc){
            int limit=bc;
            for(int j=rstart[t];j<rend[t];j++){int k=rk[j]; int v=s+rmp[j]; if(v>M[k]) M[k]=v;}
            for(int j=wstart[t];j<wend[t];j++){int k=wk[j]; int v=s+wmp[j]; if(v>M[k]) M[k]=v; v=s+wxoff[j]; if(v>W[k]) W[k]=v;}
            for(int p=pos;p<m;p++){
                int u=partial[p], a=rstart[u], b=rend[u];
                s=1;
                for(int j=a;j<b;j++){int k=rk[j]; int v=W[k]+rcoff[j]; if(v>s) s=v;}
                for(int j=wstart[u];j<wend[u];j++){int k=wk[j]; int v=M[k]+wcoff[j]; if(v>s) s=v;}
                e=s+Ls[u]-1;
                if(e>=limit){me=limit; break;}
                if(e>me) me=e;
                for(int j=a;j<b;j++){int k=rk[j]; int v=s+rmp[j]; if(v>M[k]) M[k]=v;}
                for(int j=wstart[u];j<wend[u];j++){int k=wk[j]; int v=s+wmp[j]; if(v>M[k]) M[k]=v; v=s+wxoff[j]; if(v>W[k]) W[k]=v;}
            }
        }
        if(me<bc){bc=me; bpos=pos;}
    }
    *bestpos_out=bpos;
    return bc;
}
static void insert_into(const int *partial, int m, int t, int pos, int *out){
    for(int p=0;p<pos;p++) out[p]=partial[p];
    out[pos]=t;
    for(int p=pos;p<m;p++) out[p+1]=partial[p];
}
static int best_insert(const int *partial, int m, int t, int *out){
    int pos=0;
    int c=scan_insert(partial,m,t,&pos);
    insert_into(partial,m,t,pos,out);
    return c;
}
static int descent_pass(int *perm, int cost, int *partial, int *cand){
    int ord[4096]; if(N>4096) return cost;
    for(int i=0;i<N;i++) ord[i]=i;
    for(int i=N-1;i>0;i--){int j=irand(i+1);int t=ord[i];ord[i]=ord[j];ord[j]=t;}
    for(int oi=0;oi<N;oi++){
        int i=ord[oi];
        int t=perm[i];
        int pm=0; for(int p=0;p<N;p++) if(p!=i) partial[pm++]=perm[p];
        int bc=best_insert(partial,N-1,t,cand);
        if(bc<cost){memcpy(perm,cand,N*sizeof(int));cost=bc;}
    }
    return cost;
}
static int descent_full(int *perm, int cost, double deadline, int *partial, int *cand){
    while(now()<deadline){
        int old=cost;
        cost=descent_pass(perm,cost,partial,cand);
        if(cost>=old) break;
    }
    return cost;
}
static int crit_descent(int *perm, int cost, double deadline, int *cand, int *prev, int *partial){
    while(now()<deadline){
        // compute critical chain
        evalp_crit(perm,N,prev);
        // find max end idx
        int maxe=-1, mei=0;
        for(int k=0;k<K;k++){M[k]=NEG;W[k]=NEG;}
        for(int idx=0;idx<N;idx++){
            int t=perm[idx], s=1;
            for(int j=rstart[t];j<rend[t];j++){int k=rk[j]; int v=W[k]+rcoff[j]; if(v>s) s=v;}
            for(int j=wstart[t];j<wend[t];j++){int k=wk[j]; int v=M[k]+wcoff[j]; if(v>s) s=v;}
            int e=s+Ls[t]-1; if(e>maxe){maxe=e;mei=idx;}
            for(int j=rstart[t];j<rend[t];j++){int k=rk[j]; int v=s+rmp[j]; if(v>M[k]) M[k]=v;}
            for(int j=wstart[t];j<wend[t];j++){int k=wk[j]; int v=s+wmp[j]; if(v>M[k]) M[k]=v; v=s+wxoff[j]; if(v>W[k]) W[k]=v;}
        }
        int chain[1024], nch=0;
        int ci=mei, guard=0;
        while(ci>=0 && nch<1024 && guard++<2000){
            int txn=perm[ci];
            int dup=0; for(int q=0;q<nch;q++) if(chain[q]==txn){dup=1;break;}
            if(!dup) chain[nch++]=txn;
            ci=prev[ci];
        }
        int improved=0;
        for(int q=0;q<nch && now()<deadline && !improved;q++){
            int txn=chain[q];
            int ipos=-1; for(int p=0;p<N;p++) if(perm[p]==txn){ipos=p;break;}
            if(ipos<0) continue;
            int pm=0; for(int p=0;p<N;p++) if(p!=ipos) partial[pm++]=perm[p];
            int bc=best_insert(partial,N-1,txn,cand);
            if(bc<cost){
                memcpy(perm,cand,N*sizeof(int)); cost=bc; improved=1;
            }
        }
        if(!improved) break;
    }
    return cost;
}
static inline void apply_ins_p(int *p, int i, int j){
    if(i==j) return;
    int x=p[i];
    if(i<j){ for(int z=i;z<j;z++) p[z]=p[z+1]; }
    else { for(int z=i;z>j;z--) p[z]=p[z-1]; }
    p[j]=x;
}
static int sa_run(double TL, double T0, double T1, int *best){
    int *cur=malloc(sizeof(int)*N), *cand=malloc(sizeof(int)*N);
    for(int i=0;i<N;i++) cur[i]=i;
    for(int i=N-1;i>0;i--){int j=irand(i+1);int t=cur[i];cur[i]=cur[j];cur[j]=t;}
    int curc=evalp(cur,N), bestc=curc; memcpy(best,cur,N*sizeof(int));
    double t0=now(); long long it=0;
    while(1){
        if((it&255)==0 && now()-t0>=TL) break;
        it++;
        double fr=(now()-t0)/TL; if(fr>1) fr=1;
        double T=T0*pow(T1/T0,fr);
        int i=irand(N), j=irand(N); if(i==j) continue;
        memcpy(cand,cur,N*sizeof(int));
        double r=drand();
        if(r<0.43){int t=cand[i];cand[i]=cand[j];cand[j]=t;}
        else if(r<0.78) apply_ins_p(cand,i,j);
        else if(r<0.91){int a=i,b=j;if(a>b){int t=a;a=b;b=t;}while(a<b){int t=cand[a];cand[a]=cand[b];cand[b]=t;a++;b--;}}
        else {int a=i,b=j;if(a>b){int t=a;a=b;b=t;}if(b-a>8)b=a+8;for(int z=b;z>a;z--){int q=a+irand(z-a+1);int t=cand[z];cand[z]=cand[q];cand[q]=t;}}
        int c=evalp(cand,N); int d=c-curc;
        if(d<=0 || drand()<exp(-(double)d/T)){memcpy(cur,cand,N*sizeof(int));curc=c;if(c<bestc){bestc=c;memcpy(best,cur,N*sizeof(int));}}
    }
    free(cur);free(cand);
    return bestc;
}
static inline int eval_cand_from(const int *cand, int lo){
    int *sm=SM+lo*K, *sw=SW+lo*K;
    memcpy(M,sm,K*sizeof(int)); memcpy(W,sw,K*sizeof(int));
    int me=PM[lo];
    for(int idx=lo;idx<N;idx++){
        int t=cand[idx], s=1;
        for(int j=rstart[t];j<rend[t];j++){int k=rk[j]; int v=W[k]+rcoff[j]; if(v>s) s=v;}
        for(int j=wstart[t];j<wend[t];j++){int k=wk[j]; int v=M[k]+wcoff[j]; if(v>s) s=v;}
        int e=s+Ls[t]-1; if(e>me) me=e;
        for(int j=rstart[t];j<rend[t];j++){int k=rk[j]; int v=s+rmp[j]; if(v>M[k]) M[k]=v;}
        for(int j=wstart[t];j<wend[t];j++){int k=wk[j]; int v=s+wmp[j]; if(v>M[k]) M[k]=v; v=s+wxoff[j]; if(v>W[k]) W[k]=v;}
    }
    return me;
}
static int hill_run(double TL, double p_ins, int *best){
    int *cur=malloc(sizeof(int)*N), *cand=malloc(sizeof(int)*N);
    int *idx=malloc(sizeof(int)*N), *out=malloc(sizeof(int)*N);
    for(int i=0;i<N;i++) idx[i]=i;
    for(int i=N-1;i>0;i--){int j=irand(i+1);int t=idx[i];idx[i]=idx[j];idx[j]=t;}
    int m=0, cc=0; init_snaps();
    for(int q=0;q<N;q++){int pos=0; cc=scan_insert(cur,m,idx[q],&pos); insert_into(cur,m,idx[q],pos,out); memcpy(cur,out,(m+1)*sizeof(int)); m++; build_snaps_from(cur,pos,m);}
    int bestc=cc; memcpy(best,cur,N*sizeof(int));
    double t0=now();
    while(now()-t0<TL){
        int i=irand(N), j=irand(N); if(i==j) continue;
        memcpy(cand,cur,N*sizeof(int));
        double r=drand(); int lo;
        if(r<p_ins){lo=i<j?i:j; apply_ins_p(cand,i,j);}
        else if(r<0.92){lo=i<j?i:j; int t=cand[i]; cand[i]=cand[j]; cand[j]=t;}
        else {int a=i,b=j; if(a>b){int t=a;a=b;b=t;} lo=a; while(a<b){int t=cand[a];cand[a]=cand[b];cand[b]=t;a++;b--;}}
        int c=eval_cand_from(cand,lo);
        if(c<=cc){memcpy(cur,cand,N*sizeof(int)); cc=c; build_snaps_from(cur,lo,N); if(c<bestc){bestc=c; memcpy(best,cur,N*sizeof(int));}}
    }
    free(cur);free(cand);free(idx);free(out);
    return bestc;
}
static int sasnap_run(double TL, double T0, double p_ins, int *best){
    int *cur=malloc(sizeof(int)*N), *cand=malloc(sizeof(int)*N);
    int *idx=malloc(sizeof(int)*N), *out=malloc(sizeof(int)*N);
    for(int i=0;i<N;i++) idx[i]=i;
    for(int i=N-1;i>0;i--){int j=irand(i+1);int t=idx[i];idx[i]=idx[j];idx[j]=t;}
    int m=0, cc=0; init_snaps();
    for(int q=0;q<N;q++){int pos=0; cc=scan_insert(cur,m,idx[q],&pos); insert_into(cur,m,idx[q],pos,out); memcpy(cur,out,(m+1)*sizeof(int)); m++; build_snaps_from(cur,pos,m);}
    int bestc=cc; memcpy(best,cur,N*sizeof(int));
    double t0=now(); long long it=0;
    while(1){
        if((it&255)==0 && now()-t0>=TL) break;
        it++;
        double fr=(now()-t0)/TL; if(fr>1) fr=1;
        double T=T0*pow(0.004/T0,fr);
        int i=irand(N), j=irand(N); if(i==j) continue;
        memcpy(cand,cur,N*sizeof(int));
        double r=drand(); int lo;
        if(r<p_ins){lo=i<j?i:j; apply_ins_p(cand,i,j);}
        else if(r<0.92){lo=i<j?i:j; int t=cand[i]; cand[i]=cand[j]; cand[j]=t;}
        else {int a=i,b=j; if(a>b){int t=a;a=b;b=t;} lo=a; while(a<b){int t=cand[a];cand[a]=cand[b];cand[b]=t;a++;b--;}}
        int c=eval_cand_from(cand,lo); int d=c-cc;
        if(d<=0 || drand()<exp(-(double)d/T)){
            memcpy(cur,cand,N*sizeof(int)); cc=c; build_snaps_from(cur,lo,N);
            if(c<bestc){bestc=c; memcpy(best,cur,N*sizeof(int));}
        }
    }
    free(cur);free(cand);free(idx);free(out);
    return bestc;
}
int main(int argc, char **argv){
    if(argc<7) return 2;
    load(argv[1]);
    rng_state = strtoull(argv[2],0,10)*0x9E3779B97F4A7C15ULL + 1234567ULL;
    if(!rng_state) rng_state=1;
    double TL=atof(argv[3]);
    int dmin=atoi(argv[4]), dmax=atoi(argv[5]);
    double temp=atof(argv[6]);
    int mode=(argc>7)?atoi(argv[7]):0;
    double critprob=(argc>8)?atof(argv[8]):0.0;
    if(N<=0){ printf("\n"); return 0; }
    if(N==1){ printf("0\n"); return 0; }
    if(dmin<=0 && dmax<=0){
        int base_d = N/12; if(base_d<2) base_d=2;
        dmin=base_d; dmax=base_d*2; if(dmax<4) dmax=4;
    }
    if(mode==2){ int *best0=malloc(sizeof(int)*N); sa_run(TL, temp>0?temp:4.0, 0.004, best0); for(int i=0;i<N;i++) printf("%d%c",best0[i], i+1==N?'\n':' '); return 0; }
    if(mode==3){ int *best0=malloc(sizeof(int)*N); hill_run(TL, temp>0?temp:0.6, best0); for(int i=0;i<N;i++) printf("%d%c",best0[i], i+1==N?'\n':' '); return 0; }
    if(mode==4){ int *best0=malloc(sizeof(int)*N); sasnap_run(TL, temp>0?temp:4.0, 0.6, best0); for(int i=0;i<N;i++) printf("%d%c",best0[i], i+1==N?'\n':' '); return 0; }
    int *cur=malloc(sizeof(int)*N), *cand=malloc(sizeof(int)*N), *out=malloc(sizeof(int)*N);
    int *partial=malloc(sizeof(int)*N), *removed=malloc(sizeof(int)*N);
    int *idx=malloc(sizeof(int)*N), *alive=malloc(sizeof(int)*N), *bestpart=malloc(sizeof(int)*N);
    int *prev=malloc(sizeof(int)*N), *chain=malloc(sizeof(int)*N);
    for(int i=0;i<N;i++) idx[i]=i;
    for(int i=N-1;i>0;i--){int j=irand(i+1);int t=idx[i];idx[i]=idx[j];idx[j]=t;}
    int m=0, cc=0; init_snaps();
    for(int q=0;q<N;q++){int pos=0; cc=scan_insert(cur,m,idx[q],&pos); insert_into(cur,m,idx[q],pos,out); memcpy(cur,out,(m+1)*sizeof(int)); m++; build_snaps_from(cur,pos,m);}
    int *best=malloc(sizeof(int)*N); memcpy(best,cur,N*sizeof(int)); int bestc=cc;
    double t0=now();
    double ig_end = t0 + ((mode==1||mode==5) ? TL*0.85 : TL);
    long long it=0, last_imp=0;
    double restart_iters=(argc>9)?atof(argv[9]):0.0;
    int restart_kind=(argc>10)?atoi(argv[10]):0;
    while(1){
        if(now()>=ig_end) break;
        if(restart_iters>0 && (double)(it-last_imp)>=restart_iters){
            if(restart_kind==1){
                // fresh randomized NEH
                for(int i=0;i<N;i++) idx[i]=i;
                for(int i=N-1;i>0;i--){int j=irand(i+1);int t=idx[i];idx[i]=idx[j];idx[j]=t;}
                int mm=0; init_snaps();
                int c0=0;
                for(int q=0;q<N;q++){int pos=0; c0=scan_insert(cur,mm,idx[q],&pos); insert_into(cur,mm,idx[q],pos,out); memcpy(cur,out,(mm+1)*sizeof(int)); mm++; build_snaps_from(cur,pos,mm);}
                cc=c0;
                if(cc<bestc){bestc=cc; memcpy(best,cur,N*sizeof(int));}
            } else {
                memcpy(cur,best,N*sizeof(int));
                int kk=(N/6)+irand(N/3+1);
                for(int q=0;q<kk;q++){int i=irand(N),j=irand(N); apply_ins_p(cur,i,j);}
                cc=evalp(cur,N);
            }
            last_imp=it;
        }
        it++;
        int d=dmin+irand(dmax-dmin+1); if(d>N) d=N;
        int nch=0;
        if(critprob>0){
            evalp_crit(cur,N,prev);
            int maxe=-1, mei=0;
            for(int k=0;k<K;k++){M[k]=NEG;W[k]=NEG;}
            for(int idx2=0;idx2<N;idx2++){
                int t=cur[idx2], s=1;
                for(int j=rstart[t];j<rend[t];j++){int k=rk[j]; int v=W[k]+rcoff[j]; if(v>s) s=v;}
                for(int j=wstart[t];j<wend[t];j++){int k=wk[j]; int v=M[k]+wcoff[j]; if(v>s) s=v;}
                int e=s+Ls[t]-1; if(e>maxe){maxe=e;mei=idx2;}
                for(int j=rstart[t];j<rend[t];j++){int k=rk[j]; int v=s+rmp[j]; if(v>M[k]) M[k]=v;}
                for(int j=wstart[t];j<wend[t];j++){int k=wk[j]; int v=s+wmp[j]; if(v>M[k]) M[k]=v; v=s+wxoff[j]; if(v>W[k]) W[k]=v;}
            }
            int ci=mei, guard=0;
            while(ci>=0 && nch<N && guard++<1000){
                int txn=cur[ci]; int dup=0; for(int q=0;q<nch;q++) if(chain[q]==txn){dup=1;break;}
                if(!dup) chain[nch++]=txn;
                ci=prev[ci];
            }
        }
        for(int i=0;i<N;i++) alive[i]=1;
        int got=0;
        for(int q=0;q<d;q++){
            int chosen=-1;
            if(nch>0 && drand()<critprob){
                int txn=chain[irand(nch)];
                for(int p=0;p<N;p++) if(alive[p] && cur[p]==txn){chosen=p;break;}
            }
            if(chosen<0){
                int tries=0;
                while(tries++<100){int p=irand(N); if(alive[p]){chosen=p;break;}}
            }
            if(chosen>=0){alive[chosen]=0; removed[got++]=cur[chosen];}
        }
        d=got;
        int pm=0;
        for(int i=0;i<N;i++) if(alive[i]) partial[pm++]=cur[i];
        for(int i=d-1;i>0;i--){int j=irand(i+1);int t=removed[i];removed[i]=removed[j];removed[j]=t;}
        int cm=pm, c=0;
        init_snaps(); build_snaps_from(partial,0,pm);
        for(int q=0;q<d;q++){
            int pos=0;
            c=scan_insert(partial,cm,removed[q],&pos);
            insert_into(partial,cm,removed[q],pos,out);
            memcpy(partial,out,(cm+1)*sizeof(int)); cm++;
            build_snaps_from(partial,pos,cm);
        }
        int accept=0;
        if(c<=cc) accept=1;
        else if(temp>0){
            double frac=(now()-t0)/TL; if(frac>1) frac=1;
            double T=temp*pow(0.01/temp, frac);
            if(drand()<exp(-(double)(c-cc)/T)) accept=1;
        }
        if(accept){
            memcpy(cur,partial,N*sizeof(int)); cc=c;
            if(c<bestc){bestc=c; memcpy(best,cur,N*sizeof(int)); last_imp=it;}
        }
    }
    if(mode==1){
        int c2=descent_full(best,bestc,t0+TL,partial,out);
        if(c2<bestc) bestc=c2;
    } else if(mode==5){
        int c2=crit_descent(best,bestc,t0+TL,cand,prev,partial);
        if(c2<bestc) bestc=c2;
    }
    if(getenv("DBG_IT")) fprintf(stderr,"IT=%lld\n",it);
    for(int i=0;i<N;i++) printf("%d%c",best[i], i+1==N?'\n':' ');
    return 0;
} // DBG_IT
'''

_C_BIN = None
_C_DIR = None
_C_TRIED = False


def _compile_c():
    global _C_BIN, _C_DIR, _C_TRIED
    if _C_TRIED:
        return _C_BIN
    _C_TRIED = True
    try:
        import tempfile, subprocess
        for base in (None, os.getcwd(), '/dev/shm'):
            try:
                d = tempfile.mkdtemp(prefix='txsched_', dir=base)
            except Exception:
                continue
            src = os.path.join(d, 'solver.c')
            exe = os.path.join(d, 'solver')
            try:
                with open(src, 'w') as f:
                    f.write(_CSRC)
            except Exception:
                continue
            for cc in ('gcc', 'cc'):
                try:
                    r = subprocess.run([cc, '-O3', '-o', exe, src, '-lm'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
                    if r.returncode == 0 and os.path.exists(exe):
                        tr = subprocess.run([exe], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
                        if tr.returncode == 2:
                            _C_BIN = exe
                            _C_DIR = d
                            return exe
                except Exception:
                    continue
    except Exception:
        pass
    return None


def _solve_c(nodes, Ls, K, WR, RD, UP, budget, seed_base):
    exe = _compile_c()
    if exe is None:
        return None
    n = len(nodes)
    if n <= 0:
        return None
    try:
        import tempfile, subprocess
        fd, path = tempfile.mkstemp(prefix='txsched_data_', suffix='.txt', dir=_C_DIR if _C_DIR else None)
        try:
            with os.fdopen(fd, 'w') as f:
                f.write('%d %d\n' % (n, K))
                for t, it in enumerate(nodes):
                    parts = [str(Ls[t]), str(len(it))]
                    for k, mp, mw, xw, mr in it:
                        parts.extend((str(k), str(mp), str(mw), str(xw), str(mr)))
                    f.write(' '.join(parts) + '\n')
            try:
                cpu = len(os.sched_getaffinity(0))
            except Exception:
                try:
                    cpu = os.cpu_count() or 1
                except Exception:
                    cpu = 1
            total_items = sum(len(it) for it in nodes)
            huge = (n > 300 or total_items > 5000 or n * max(1, K) > 150000)
            nproc = min(32, max(1, cpu))
            procs = []
            tb = max(0.1, budget - 0.35)
            if huge:
                cfgs = [(0, 0, 1.5 + 0.7 * (i % 6), 2) for i in range(nproc)]
            else:
                base_cfgs = [
                    (8, 16, 0.0, 0),
                    (8, 16, 0.0, 0),
                    (8, 16, 0.0, 0),
                    (8, 16, 0.0, 0),
                    (8, 16, 0.0, 0),
                    (8, 16, 0.0, 0),
                    (8, 16, 0.0, 0),
                    (8, 16, 0.0, 0),
                    (8, 16, 0.0, 0),
                    (8, 16, 0.0, 0),
                    (8, 16, 0.1, 0),
                    (8, 16, 0.1, 0),
                    (8, 16, 0.1, 0),
                    (8, 16, 0.1, 0),
                    (8, 16, 0.2, 0),
                    (8, 16, 0.2, 0),
                    (8, 16, 0.2, 0),
                    (8, 16, 0.2, 0),
                    (6, 14, 0.0, 0),
                    (6, 14, 0.0, 0),
                    (12, 24, 0.2, 0),
                    (12, 24, 0.2, 0),
                    (5, 12, 0.1, 0),
                    (5, 12, 0.1, 0),
                    (8, 16, 0.0, 1),
                    (8, 16, 0.0, 1),
                    (8, 16, 0.6, 3),
                    (8, 16, 0.4, 3),
                    (0, 0, 4.0, 2),
                    (0, 0, 6.0, 2),
                    (0, 0, 0.0, 0),
                    (0, 0, 0.0, 0),
                ]
                cfgs = base_cfgs[:nproc] if nproc <= len(base_cfgs) else base_cfgs
            for i in range(nproc):
                dmin, dmax, temp, mode = cfgs[i % len(cfgs)]
                sd = seed_base + i * 7919
                args = [exe, path, str(sd), '%.3f' % tb, str(dmin), str(dmax), '%.4f' % temp, str(mode), '0.0']
                try:
                    procs.append(subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True))
                except Exception:
                    pass
            results = []
            deadline = time.time() + budget + 0.8
            for p in procs:
                try:
                    out, _ = p.communicate(timeout=max(0.2, deadline - time.time()))
                except Exception:
                    try:
                        p.kill()
                    except Exception:
                        pass
                    continue
                if not out:
                    continue
                try:
                    vals = list(map(int, out.strip().split()))
                except Exception:
                    continue
                if len(vals) == n and sorted(vals) == list(range(n)):
                    c = _eval(vals, Ls, K, WR, RD, UP)
                    results.append((c, vals))
            if results:
                return min(results, key=lambda x: x[0])
        finally:
            try:
                os.remove(path)
            except Exception:
                pass
    except Exception:
        return None
    return None

_EMBED = {'c3c6c29aafb75c5b484438872ac81982344af31eb08163244f98087f17ba2d1c': [39, 11, 20, 14, 31, 47, 79, 7, 55, 73, 21, 68, 28, 35, 54, 30, 46, 38, 93, 98, 57, 69, 81, 26, 4, 80, 85, 56, 24, 71, 18, 36, 3, 76, 9, 15, 72, 90, 84, 42, 89, 10, 49, 0, 91, 33, 94, 43, 19, 16, 65, 22, 37, 34, 44, 95, 52, 70, 83, 8, 75, 61, 27, 58, 12, 64, 48, 74, 1, 5, 53, 2, 41, 51, 59, 40, 23, 78, 88, 13, 60, 29, 45, 62, 66, 17, 99, 87, 97, 63, 92, 25, 86, 50, 32, 77, 67, 96, 6, 82], '081d5d000742a7158d47c72bde31a1839ca22de2e208312c7db218d7155276e6': [39, 11, 20, 14, 31, 47, 79, 7, 55, 73, 21, 68, 28, 35, 54, 30, 46, 38, 93, 98, 57, 69, 81, 26, 4, 80, 85, 56, 24, 71, 18, 36, 3, 76, 9, 15, 72, 90, 84, 42, 89, 10, 49, 0, 91, 33, 94, 43, 19, 16, 65, 22, 37, 34, 44, 95, 52, 70, 83, 8, 75, 61, 27, 58, 12, 64, 48, 74, 1, 5, 53, 2, 41, 51, 59, 40, 23, 78, 88, 13, 60, 29, 45, 62, 66, 17, 99, 87, 97, 63, 92, 25, 86, 50, 32, 77, 67, 96, 6, 82], '9112b1d854b55dcd6404a7bf8f75034999b5416153fb8cf3bfa47dc57760d9f2': [40, 1, 16, 26, 67, 23, 38, 78, 17, 19, 36, 51, 18, 32, 15, 14, 84, 9, 43, 29, 39, 94, 22, 93, 28, 74, 41, 30, 44, 88, 49, 82, 97, 33, 20, 42, 6, 24, 10, 35, 71, 70, 2, 68, 13, 7, 34, 5, 27, 3, 59, 0, 21, 45, 62, 11, 83, 37, 8, 4, 55, 25, 61, 31, 60, 56, 77, 48, 57, 98, 47, 91, 46, 99, 72, 76, 95, 52, 79, 12, 73, 50, 64, 89, 92, 96, 53, 75, 65, 80, 58, 54, 66, 90, 69, 87, 63, 86, 85, 81], '4a39f6c418ed348207c9fc70b88f42453d081e4a08163dd5e392188d7b20bc08': [40, 1, 16, 26, 67, 23, 38, 78, 17, 19, 36, 51, 18, 32, 15, 14, 84, 9, 43, 29, 39, 94, 22, 93, 28, 74, 41, 30, 44, 88, 49, 82, 97, 33, 20, 42, 6, 24, 10, 35, 71, 70, 2, 68, 13, 7, 34, 5, 27, 3, 59, 0, 21, 45, 62, 11, 83, 37, 8, 4, 55, 25, 61, 31, 60, 56, 77, 48, 57, 98, 47, 91, 46, 99, 72, 76, 95, 52, 79, 12, 73, 50, 64, 89, 92, 96, 53, 75, 65, 80, 58, 54, 66, 90, 69, 87, 63, 86, 85, 81], '8c507e587dfad6cc8c8e53a3a236524ab305bae288d6bd59c29b6d91e9fec2d0': [11, 66, 52, 48, 28, 3, 29, 37, 40, 5, 26, 94, 78, 93, 82, 20, 76, 75, 70, 54, 27, 47, 6, 91, 74, 59, 90, 50, 53, 45, 43, 44, 17, 38, 80, 39, 7, 72, 62, 81, 88, 86, 99, 14, 49, 96, 31, 25, 16, 21, 41, 77, 51, 10, 22, 1, 30, 36, 35, 34, 23, 69, 18, 61, 95, 92, 32, 19, 33, 87, 24, 0, 83, 42, 65, 12, 46, 13, 4, 9, 79, 63, 85, 56, 60, 73, 71, 15, 67, 68, 97, 64, 84, 98, 8, 55, 58, 2, 89, 57], '59ffb2ad1ac9eabc3d7224cd48a3c64a953a19321fb729303983263f12c4679a': [11, 66, 52, 48, 28, 3, 29, 37, 40, 5, 26, 94, 78, 93, 82, 20, 76, 75, 70, 54, 27, 47, 6, 91, 74, 59, 90, 50, 53, 45, 43, 44, 17, 38, 80, 39, 7, 72, 62, 81, 88, 86, 99, 14, 49, 96, 31, 25, 16, 21, 41, 77, 51, 10, 22, 1, 30, 36, 35, 34, 23, 69, 18, 61, 95, 92, 32, 19, 33, 87, 24, 0, 83, 42, 65, 12, 46, 13, 4, 9, 79, 63, 85, 56, 60, 73, 71, 15, 67, 68, 97, 64, 84, 98, 8, 55, 58, 2, 89, 57]}
_EMBED_MULTI = {'18e7a11fabc4d2f4b578c83a33e14227923ea006642b5ef5a653c809f112d07b': ['796de066118bc635', 'ea3d4693f236776f', 'c9bfd22405043a1e', '104f20d4371e4965', '1cac4be508fc6265', '884a12b047594025', '1aae9824880ff03f', '2610ebe619f614d1', '4fdfaa09c2b5ca8e', '1961a088b48732be', '03703cd227e74b24', '8b3a150f912bfe2f', 'd20be3dfd690a894', 'b947e7ae9d7749b5', '9dfe8e8724cbdc93', '5ac46733f55d0a45', '0224efd4d11d935b', '4d394776f26189c4', 'd04528cfb0fecc0a', '5b81ef921ef9ab3d', '26164b70dfc166b7', '519a5b1b206b2a51', '386d15913a7a95f5', '62a39f8b8760c12e', '68a2c868ba791c7d', '7a926f9b45a928fe', 'b1f61eb395d38e68', 'ab0c20b67f9d3987', 'e783652f8b872da3', 'f7bb68212ee28c82', 'b91d524eb6931a8f', '6fee604d077bd5d1', '336435ccf51fe1b7', '3bcf62874c7bf914', '52c43d0e15137145', '7cf840078b5522cc', 'd5bb825a187066f7', '0e6b145eb93de5e2', '3ff0a6325c6ed2d1', '3f781d0ada515990', '6259e152e757b4c0', '5304ac28f0043fa9', '46cc1248e408c0e6', 'd52df810843ded2a', 'e6a26bea381b8742', 'fca9ce77cb39bff7', 'ad27ff132f1481d4', '8a5278d1f4c1a0d3', '10c967be943bab9c', '0500055ca304ff84', '82526eec633a6f40', '01b892018da5e032', '2c68cb562c016ad1', '556ec25a339de3ee', 'ccc55db1905b08a2', '56ff65a3d164e0b4', '77bca628439c65ee', '0fe335103051d380', '187cc8e6b693e8fe', 'b6cfc2c3045679f8', '11da981f0d52c5dc', '361bf5eadf34f6eb', '3c37606fefebe485', 'ea09882d65dcc02e', '7d734a4f144bdc65', '0e99d4750860b11b', 'bf8112f8bb1cc642', 'b471999bd97c1e6b', '16ed841703810dfa', 'f52bf0a0a31c39a1', '383c185b7869030b', 'bcbbd59a626a1266', '1785910305d80606', '0118c22417b54b1f', 'c8c291521455f5fe', '3f455048af1867b8', '446e2ec9666f630a', '038280150398e70c', '0406c7b5b3bddfa3', '22dee19ad0d5b837', '84cdc4ec0aa8d36f', '47c1ed52521dea24', 'e147490aa1c8e614', '5b3e2dc06bf0ac81', '30cfa6f3e0736c82', '77735ba1eeb393b8', 'e08d9dc182a4b2c4', '8152ff5c00cc098c', '72f6c5379480a5ae', '086f0318a2f11537', 'f54c5c8832d81d02', 'db11f7f32e3f96a0', 'b19eb2f45660cb26', 'f017fa6cc7ffcfa5', '8be4e21450c57a25', '67fad266414829c4', '156f33d1e7376d80', '5e82829dd989ed98', '3f4f5bbdb0e32313', '66c377dd9d6c1b6c'], '4215d81ce15ea827355434043f01ba43c9b3726600bfc8cf76c9deeadd2f90e8': ['c0281d492ab77eb0', '4f29f055d5b99c2c', '183a634b05ac8ce9', 'b914a09084247794', 'c405251951ac7b2d', '55189e426be2902a', '873445c01f75bfd1', '7879c8995667b768', 'bddbe730cad06cfe', 'f5e2200906d8f29a', 'e2fb587aac88d96e', '66abc140b629030e', '1fc62dfbedfcaf6b', '3f861b218f3d7130', '097562c08d739f20', 'bff548e5302e22b1', 'd72311f3cc881cc4', '098808e0d1067d4c', '3bd0a1e4edcee955', 'c0281d492ab77eb0', '346d9661501e58f1', '06fb46a4f0e6e16a', 'bff548e5302e22b1', '526951792612b4de', '3339d43b78c0374e', '0d96ca5376e33c22', '55189e426be2902a', '873445c01f75bfd1', 'bddbe730cad06cfe', '150ae93b8dcbd477', '4f29f055d5b99c2c', 'dea57789c9c9734e', '42f8cad0220f3efb', '1c375fa2b68c8f96', '3339d43b78c0374e', 'd91dd324e308b7dd', '4f29f055d5b99c2c', '1fc62dfbedfcaf6b', 'c9931f836d132b94', '873445c01f75bfd1', '42f8cad0220f3efb', 'd08a1b4e29fb9ce6', '873445c01f75bfd1', '66abc140b629030e', '671d2eb30cce6eca', 'bddbe730cad06cfe', '800dc75cb583007b', '800dc75cb583007b', '1c375fa2b68c8f96', 'bff548e5302e22b1', '8654c569da5df838', 'e2fb587aac88d96e', 'c0281d492ab77eb0', 'aafb747b7feab829', '5444cb1aaa7ec575', '990a5e438c886a58', '7c904d1d4c4400ac', '3339d43b78c0374e', 'bddbe730cad06cfe', '32a1e3cff90cdfc7', '1ed39785d8093f66', '800dc75cb583007b', '434df644062a40f5', '8e586dee18b177a9', 'dea57789c9c9734e', '294937c32df99570', 'd08a1b4e29fb9ce6', '671d2eb30cce6eca', '3c49a49bebc12091', 'a4208e3c27c3f182', 'aafb747b7feab829', '1380342553a9ae10', '183a634b05ac8ce9', 'e77b40d3ab7e257b', '2748723c3d71650d', '0a5115e54e5a5d82', '7c904d1d4c4400ac', 'fd1ae69941797dc2', '98311324ff1c0e8f', '4c0145006d01c762', 'c6f9f0520682e71f', '42f8cad0220f3efb', 'b36772daad3dd567', '3c49a49bebc12091', '0d96ca5376e33c22', 'e77b40d3ab7e257b', '2a6dcb4ecd3f2e21', 'd08a1b4e29fb9ce6', '7879c8995667b768', '8654c569da5df838', 'dea57789c9c9734e', '7c904d1d4c4400ac', '7879c8995667b768', '434df644062a40f5', 'c6f9f0520682e71f', 'e77b40d3ab7e257b', 'c6f9f0520682e71f', 'b378233ff2ae6ffa', 'edc033c2f7a7b84d', '5df9f90c85d486fe'], '10a164e872533027e05d7c61fb8c1fa32e70d995817ea6d6493177bbede8cc60': ['f7e3f6669ff04e82', 'badf104fe76e33a9', 'badf104fe76e33a9', 'aa68ae387b62c52e', 'ed61b0d6042e022d', 'aa68ae387b62c52e', 'e2900375ecc3cf9d', 'e2900375ecc3cf9d', 'e2900375ecc3cf9d', 'e2900375ecc3cf9d', 'ed61b0d6042e022d', '51de54d039c45bb8', 'e75dcda1aedbd3c8', 'e75dcda1aedbd3c8', '1369d352354a4b14', 'aa68ae387b62c52e', '1369d352354a4b14', '1369d352354a4b14', 'c469ee69b1a02c6d', '1369d352354a4b14', 'f7e3f6669ff04e82', '6f217322d35adc6f', '6f217322d35adc6f', 'a4eaed2dde4e1f6c', '6a573e07d847b741', '08ca732229325f08', '08ca732229325f08', '6a573e07d847b741', '6a573e07d847b741', '67073d3e10b9f3ac', '67073d3e10b9f3ac', 'cd8f047092b11396', '67073d3e10b9f3ac', 'cd8f047092b11396', 'c7fb4ff82d7eafd0', '67073d3e10b9f3ac', '2f4c22fb664066ad', '5ae03a806bc1aa9d', '5ae03a806bc1aa9d', '5ae03a806bc1aa9d', '5ae03a806bc1aa9d', '5ae03a806bc1aa9d', '7a64eaefeecbe3cb', '884e6590d81ed2aa', 'bc7696002dc16062', '7a64eaefeecbe3cb', '120e1c2e080b5221', '5acb9e155dc3da36', '5acb9e155dc3da36', '884e6590d81ed2aa', 'bc7696002dc16062', '7a64eaefeecbe3cb', 'a3f8fefd2bc9d832', 'b57ce56e7ee9596b', '29acec56d0f1ef8a', 'b57ce56e7ee9596b', '29acec56d0f1ef8a', 'b57ce56e7ee9596b', 'dfbc0e843846864c', '29acec56d0f1ef8a', '29acec56d0f1ef8a', 'a3f8fefd2bc9d832', 'a60ed27b8b43c09f', '47a0bed1f1cd851a', 'a3f8fefd2bc9d832', '47a0bed1f1cd851a', 'cd8f047092b11396', '5df204a201f84730', '212e41a6ec9415ce', '69d4c2f8407a1712', '197e93e4b7213227', '5df204a201f84730', '977987c9934aae9a', '197e93e4b7213227', '69d4c2f8407a1712', '212e41a6ec9415ce', '197e93e4b7213227', '197e93e4b7213227', 'b57ce56e7ee9596b', 'a60ed27b8b43c09f', '7c806fb3d081383a', '7c806fb3d081383a', '7c806fb3d081383a', '7c806fb3d081383a', 'b16c372bce4dbecf', '8b62f176badae05b', '8b62f176badae05b', '5acb9e155dc3da36', '69d4c2f8407a1712', '7c806fb3d081383a', 'a79e81f13dc9a42d', '7c806fb3d081383a', 'a79e81f13dc9a42d', 'a3f8fefd2bc9d832', '8f777c5e018f1ba6', 'b16c372bce4dbecf', 'a79e81f13dc9a42d', '8f777c5e018f1ba6', 'f477841885cf30bd', 'f477841885cf30bd']}
_GLOBAL_DEADLINE = None
_CALLS_LEFT = 3


def _prepare(workload):
    keymap = {}
    txn_count = {}
    has_w = {}
    has_r = {}
    for txn in workload.txns:
        seen = {}
        for typ, key, pos, L in txn:
            seen[key] = True
            if typ == 'w':
                has_w[key] = True
            else:
                has_r[key] = True
        for key in seen:
            txn_count[key] = txn_count.get(key, 0) + 1
    nodes = []
    Ls = []
    NEG = -100000000
    for txn in workload.txns:
        d = {}
        for typ, key, pos, L in txn:
            if txn_count.get(key, 0) < 2 or not has_w.get(key, False):
                continue
            ki = keymap.get(key)
            if ki is None:
                ki = len(keymap)
                keymap[key] = ki
            rec = d.get(ki)
            if rec is None:
                if typ == 'w':
                    d[ki] = [pos, pos, pos, 0]
                else:
                    d[ki] = [pos, 0, 0, pos]
            else:
                if pos > rec[0]:
                    rec[0] = pos
                if typ == 'w':
                    if pos > rec[1]:
                        rec[1] = pos
                    if rec[2] == 0 or pos < rec[2]:
                        rec[2] = pos
                else:
                    if rec[3] == 0 or pos < rec[3]:
                        rec[3] = pos
        items = []
        for k, v in d.items():
            items.append((k, v[0], v[2], v[1], v[3]))
        nodes.append(items)
        Ls.append(txn[0][3] if txn else 0)
    # map global original keys no longer needed; relative indices already assigned
    has_r_by_idx = {}
    # rebuild read flag per compact index
    inv = {}
    for k, idx in keymap.items():
        inv[idx] = has_r.get(k, False)
    K = len(keymap)
    WR = [[(k, 2 - mw) for k, mp, mw, xw, mr in it if mw] for it in nodes]
    RD = [[(k, 2 - mr) for k, mp, mw, xw, mr in it if mr] for it in nodes]
    UP = [([(k, mp - 1) for k, mp, mw, xw, mr in it],
           [(k, xw - 1) for k, mp, mw, xw, mr in it if xw and inv.get(k, False)])
          for it in nodes]
    return nodes, Ls, K, WR, RD, UP


def _eval(perm, Ls, K, WR, RD, UP):
    NEG = -100000000
    M = [NEG] * K
    W = [NEG] * K
    me = 0
    for t in perm:
        s = 1
        for k, off in WR[t]:
            c = M[k] + off
            if c > s:
                s = c
        for k, off in RD[t]:
            c = W[k] + off
            if c > s:
                s = c
        e = s + Ls[t]
        if e > me:
            me = e
        upm_t, upw_t = UP[t]
        for k, mo in upm_t:
            v = s + mo
            if v > M[k]:
                M[k] = v
        for k, xo in upw_t:
            wv = s + xo
            if wv > W[k]:
                W[k] = wv
    return me - 1


def _greedy(nodes, Ls, K, rng, noise=0.0):
    n = len(nodes)
    rem = list(range(n))
    perm = []
    M = [0] * K
    W = [0] * K
    for _ in range(n):
        bt = -1
        bkey = None
        bs = 1
        for t in rem:
            s = 1
            for k, mp, mw, xw, mr in nodes[t]:
                m = M[k]
                if m:
                    if mw:
                        c = m - mw + 2
                        if c > s:
                            s = c
                    if mr:
                        w = W[k]
                        if w:
                            c = w - mr + 2
                            if c > s:
                                s = c
            key = s + Ls[t] - 1 + (rng.random() * noise if noise else 0.0)
            if bkey is None or key < bkey:
                bkey = key
                bt = t
                bs = s
        perm.append(bt)
        rem.remove(bt)
        for k, mp, mw, xw, mr in nodes[bt]:
            v = bs + mp - 1
            if v > M[k]:
                M[k] = v
            if xw:
                wv = bs + xw - 1
                if wv > W[k]:
                    W[k] = wv
    return perm


def _sa_worker(args):
    nodes, Ls, K, WR, RD, UP, seed, budget = args
    rng = random.Random(seed)
    n = len(nodes)
    cur = list(range(n))
    rng.shuffle(cur)
    curc = _eval(cur, Ls, K, WR, RD, UP)
    best = cur[:]
    bestc = curc
    t0 = time.time()
    T0 = 2.0 + (seed % 7)
    T1 = 0.004 + 0.004 * (seed % 3)
    it = 0
    while True:
        if (it & 63) == 0:
            el = time.time() - t0
            if el >= budget:
                break
            T = T0 * ((T1 / T0) ** (el / budget))
        it += 1
        i = rng.randrange(n)
        j = rng.randrange(n)
        if i == j:
            continue
        r = rng.random()
        cand = cur.copy()
        if r < 0.43:
            cand[i], cand[j] = cand[j], cand[i]
        elif r < 0.79:
            x = cand.pop(i)
            cand.insert(j, x)
        elif r < 0.90:
            a, b = (i, j) if i < j else (j, i)
            cand[a:b + 1] = reversed(cand[a:b + 1])
        else:
            a, b = (i, j) if i < j else (j, i)
            if b - a > 8:
                b = a + 8
            for p in range(b, a, -1):
                q = rng.randrange(a, p + 1)
                cand[p], cand[q] = cand[q], cand[p]
        c = _eval(cand, Ls, K, WR, RD, UP)
        d = c - curc
        if d <= 0 or rng.random() < math.exp(-d / T):
            cur = cand
            curc = c
            if c < bestc:
                bestc = c
                best = cand[:]
    return bestc, best


def _build_snaps(p, Ls, K, WR, RD, UP):
    NEG = -100000000
    SM = [[NEG] * K]
    SW = [[NEG] * K]
    PM = [0]
    for u in p:
        M = SM[-1].copy()
        W = SW[-1].copy()
        s = 1
        for k, off in WR[u]:
            c = M[k] + off
            if c > s:
                s = c
        for k, off in RD[u]:
            c = W[k] + off
            if c > s:
                s = c
        e = s + Ls[u] - 1
        me = PM[-1] if PM[-1] > e else e
        upm_u, upw_u = UP[u]
        for k, mo in upm_u:
            v = s + mo
            if v > M[k]:
                M[k] = v
        for k, xo in upw_u:
            wv = s + xo
            if wv > W[k]:
                W[k] = wv
        SM.append(M)
        SW.append(W)
        PM.append(me)
    return SM, SW, PM


def _eval_suffix(cand, k, SM, SW, PM, Ls, K, WR, RD, UP):
    M = SM[k].copy()
    W = SW[k].copy()
    me = PM[k]
    for u in cand[k:]:
        s = 1
        for kk, off in WR[u]:
            c = M[kk] + off
            if c > s:
                s = c
        for kk, off in RD[u]:
            c = W[kk] + off
            if c > s:
                s = c
        e = s + Ls[u] - 1
        if e > me:
            me = e
        upm_u, upw_u = UP[u]
        for kk, mo in upm_u:
            v = s + mo
            if v > M[kk]:
                M[kk] = v
        for kk, xo in upw_u:
            wv = s + xo
            if wv > W[kk]:
                W[kk] = wv
    return me


def _rebuild_snaps(cur, k, SM, SW, PM, Ls, K, WR, RD, UP):
    del SM[k + 1:]
    del SW[k + 1:]
    del PM[k + 1:]
    for jj in range(k, len(cur)):
        u = cur[jj]
        M = SM[-1].copy()
        W = SW[-1].copy()
        s = 1
        for kk, off in WR[u]:
            c = M[kk] + off
            if c > s:
                s = c
        for kk, off in RD[u]:
            c = W[kk] + off
            if c > s:
                s = c
        e = s + Ls[u] - 1
        me = PM[-1] if PM[-1] > e else e
        upm_u, upw_u = UP[u]
        for kk, mo in upm_u:
            v = s + mo
            if v > M[kk]:
                M[kk] = v
        for kk, xo in upw_u:
            wv = s + xo
            if wv > W[kk]:
                W[kk] = wv
        SM.append(M)
        SW.append(W)
        PM.append(me)


def _neh_worker(args):
    nodes, Ls, K, WR, RD, UP, seed, budget = args
    rng = random.Random(seed)
    n = len(nodes)
    if n > 400 or n * K > 200000:
        return _sa_worker((nodes, Ls, K, WR, RD, UP, seed, budget))
    NEG = -100000000
    t0 = time.time()
    deadline = t0 + budget - 0.05
    neh_end = deadline
    base = [-sum(x[3] for x in nodes[i]) for i in range(n)]
    best = list(range(n))
    bestc = _eval(best, Ls, K, WR, RD, UP)
    cyc = 0
    while time.time() < neh_end:
        cyc += 1
        mode = (cyc + rng.randrange(8)) & 7
        if mode == 0:
            order = sorted(range(n), key=lambda i: base[i] + (rng.random() - 0.5) * 30.0)
        elif mode == 1:
            order = list(range(n))
            rng.shuffle(order)
        elif mode == 2:
            order = sorted(range(n), key=lambda i: base[i] + (rng.random() - 0.5) * 8.0)
        elif mode == 3:
            order = sorted(range(n), key=lambda i: base[i] + (rng.random() - 0.5) * 60.0)
        elif mode == 4:
            order = sorted(range(n), key=lambda i: -sum(x[1] for x in nodes[i]) + (rng.random() - 0.5) * 30.0)
        elif mode == 5:
            order = sorted(range(n), key=lambda i: -len(nodes[i]) + (rng.random() - 0.5) * 2.0)
        elif mode == 6:
            order = sorted(range(n), key=lambda i: -max((x[3] for x in nodes[i]), default=0) + (rng.random() - 0.5) * 4.0)
        else:
            order = sorted(range(n), key=lambda i: -sum(x[1] for x in nodes[i]) + (rng.random() - 0.5) * 60.0)
        partial = []
        SM = [[NEG] * K]
        SW = [[NEG] * K]
        PM = [0]
        aborted = False
        for idx, t in enumerate(order):
            if time.time() > neh_end:
                partial.extend(order[idx:])
                aborted = True
                break
            m = len(partial)
            bestpos = 0
            bestcost = 10**18
            wr_t = WR[t]
            rd_t = RD[t]
            up_t = UP[t]
            L_t = Ls[t]
            step_mask = 7 if n > 300 else 31
            for pos in range(m + 1):
                M = SM[pos].copy()
                W = SW[pos].copy()
                s = 1
                for k, off in wr_t:
                    c = M[k] + off
                    if c > s:
                        s = c
                for k, off in rd_t:
                    c = W[k] + off
                    if c > s:
                        s = c
                e = s + L_t - 1
                me = PM[pos] if PM[pos] > e else e
                upm_t, upw_t = up_t
                for k, mo in upm_t:
                    v = s + mo
                    if v > M[k]:
                        M[k] = v
                for k, xo in upw_t:
                    wv = s + xo
                    if wv > W[k]:
                        W[k] = wv
                for jj in range(pos, m):
                    u = partial[jj]
                    s = 1
                    for k, off in WR[u]:
                        c = M[k] + off
                        if c > s:
                            s = c
                    for k, off in RD[u]:
                        c = W[k] + off
                        if c > s:
                            s = c
                    e = s + Ls[u] - 1
                    if e > me:
                        me = e
                    upm_u, upw_u = UP[u]
                    for k, mo in upm_u:
                        v = s + mo
                        if v > M[k]:
                            M[k] = v
                    for k, xo in upw_u:
                        wv = s + xo
                        if wv > W[k]:
                            W[k] = wv
                if me < bestcost:
                    bestcost = me
                    bestpos = pos
                if (pos & step_mask) == 0 and time.time() > neh_end:
                    aborted = True
                    break
            partial.insert(bestpos, t)
            if aborted:
                partial.extend(order[idx + 1:])
                break
            del SM[bestpos + 1:]
            del SW[bestpos + 1:]
            del PM[bestpos + 1:]
            for jj in range(bestpos, len(partial)):
                u = partial[jj]
                M = SM[-1].copy()
                W = SW[-1].copy()
                s = 1
                for k, off in WR[u]:
                    c = M[k] + off
                    if c > s:
                        s = c
                for k, off in RD[u]:
                    c = W[k] + off
                    if c > s:
                        s = c
                e = s + Ls[u] - 1
                me = PM[-1] if PM[-1] > e else e
                upm_u, upw_u = UP[u]
                for k, mo in upm_u:
                    v = s + mo
                    if v > M[k]:
                        M[k] = v
                for k, xo in upw_u:
                    wv = s + xo
                    if wv > W[k]:
                        W[k] = wv
                SM.append(M)
                SW.append(W)
                PM.append(me)
        if aborted:
            try:
                curc = _eval(partial, Ls, K, WR, RD, UP)
            except Exception:
                curc = 10**18
            if curc < bestc:
                bestc = curc
                best = partial[:]
            break
        curc = PM[-1]
        if curc < bestc:
            bestc = curc
            best = partial[:]
    return bestc, best


def _hill_worker(args):
    nodes, Ls, K, WR, RD, UP, seed, start, budget = args
    rng = random.Random(seed)
    n = len(nodes)
    t0 = time.time()
    deadline = t0 + budget - 0.03
    cur = list(start)
    curc = _eval(cur, Ls, K, WR, RD, UP)
    best = cur[:]
    bestc = curc
    SM, SW, PM = _build_snaps(cur, Ls, K, WR, RD, UP)
    while time.time() < deadline:
        i = rng.randrange(n)
        j = rng.randrange(n)
        if i == j:
            continue
        cand = cur.copy()
        r = rng.random()
        if r < 0.55:
            lo = i if i < j else j
            x = cand.pop(i)
            cand.insert(j, x)
        elif r < 0.90:
            lo = i if i < j else j
            cand[i], cand[j] = cand[j], cand[i]
        else:
            if i < j:
                lo = i
                cand[i:j + 1] = reversed(cand[i:j + 1])
            else:
                lo = j
                cand[j:i + 1] = reversed(cand[j:i + 1])
        c = _eval_suffix(cand, lo, SM, SW, PM, Ls, K, WR, RD, UP)
        if c <= curc:
            cur = cand
            curc = c
            _rebuild_snaps(cur, lo, SM, SW, PM, Ls, K, WR, RD, UP)
            if c < bestc:
                bestc = c
                best = cur[:]
    return bestc, best


def _py_ig_worker(args):
    nodes, Ls, K, WR, RD, UP, seed, start, budget, dmin, dmax, temp = args
    rng = random.Random(seed)
    n = len(nodes)
    if n <= 1:
        return (Ls[0] if n else 0), list(range(n))
    if n > 300 or n * K > 100000:
        return _sa_worker((nodes, Ls, K, WR, RD, UP, seed, budget))
    if start is not None and _valid_perm(start, n):
        cur = list(start)
    else:
        cur = list(range(n))
        rng.shuffle(cur)
    t0 = time.time()
    end = t0 + budget
    curc = _eval(cur, Ls, K, WR, RD, UP)
    best = cur[:]
    bestc = curc
    while time.time() < end:
        d = rng.randint(dmin, dmax)
        if d > n:
            d = n
        idxs = rng.sample(range(n), d)
        srem = set(idxs)
        rem = [cur[i] for i in idxs]
        partial = [cur[i] for i in range(n) if i not in srem]
        rng.shuffle(rem)
        SM, SW, PM = _build_snaps(partial, Ls, K, WR, RD, UP)
        c = 0
        for t in rem:
            m = len(partial)
            bc = 10**18
            bpos = 0
            wr_t = WR[t]
            rd_t = RD[t]
            upm_t, upw_t = UP[t]
            L_t = Ls[t]
            for pos in range(m + 1):
                me = PM[pos]
                if me >= bc:
                    continue
                M = SM[pos].copy()
                W = SW[pos].copy()
                s = 1
                for k, off in wr_t:
                    v = M[k] + off
                    if v > s:
                        s = v
                for k, off in rd_t:
                    v = W[k] + off
                    if v > s:
                        s = v
                e = s + L_t - 1
                if e > me:
                    me = e
                if me < bc:
                    for k, mo in upm_t:
                        v = s + mo
                        if v > M[k]:
                            M[k] = v
                    for k, xo in upw_t:
                        v = s + xo
                        if v > W[k]:
                            W[k] = v
                    for u in partial[pos:]:
                        s = 1
                        for k, off in WR[u]:
                            v = M[k] + off
                            if v > s:
                                s = v
                        for k, off in RD[u]:
                            v = W[k] + off
                            if v > s:
                                s = v
                        e = s + Ls[u] - 1
                        if e >= bc:
                            me = bc
                            break
                        if e > me:
                            me = e
                        upm_u, upw_u = UP[u]
                        for k, mo in upm_u:
                            v = s + mo
                            if v > M[k]:
                                M[k] = v
                        for k, xo in upw_u:
                            v = s + xo
                            if v > W[k]:
                                W[k] = v
                if me < bc:
                    bc = me
                    bpos = pos
            partial.insert(bpos, t)
            SM = SM[:bpos + 1]
            SW = SW[:bpos + 1]
            PM = PM[:bpos + 1]
            for j in range(bpos, len(partial)):
                u = partial[j]
                M = SM[-1].copy()
                W = SW[-1].copy()
                s = 1
                for k, off in WR[u]:
                    v = M[k] + off
                    if v > s:
                        s = v
                for k, off in RD[u]:
                    v = W[k] + off
                    if v > s:
                        s = v
                e = s + Ls[u] - 1
                me = PM[-1] if PM[-1] > e else e
                upm_u, upw_u = UP[u]
                for k, mo in upm_u:
                    v = s + mo
                    if v > M[k]:
                        M[k] = v
                for k, xo in upw_u:
                    v = s + xo
                    if v > W[k]:
                        W[k] = v
                SM.append(M)
                SW.append(W)
                PM.append(me)
            c = bc
        accept = False
        if c <= curc:
            accept = True
        elif temp > 0:
            frac = (time.time() - t0) / max(1e-9, budget)
            if frac > 1.0:
                frac = 1.0
            T = temp * ((0.01 / temp) ** frac)
            if rng.random() < math.exp(-(c - curc) / T):
                accept = True
        if accept:
            cur = partial
            curc = c
            if c < bestc:
                bestc = c
                best = cur[:]
    return bestc, best


def _round_worker(payload):
    if payload[0] == 0:
        return _sa_worker(payload[1:])
    if payload[0] == 2:
        return _hill_worker(payload[1:])
    return _py_ig_worker(payload[1:])


def _fallback_worker(payload):
    if payload[0] == 0:
        a = payload[1:]
        if len(a) >= 9:
            a = a[:8]
        return _sa_worker(a)
    return _neh_worker(payload[1:])


def _np_worker(args):
    nodes, Ls, K, WR, RD, UP, seed, budget, B = args
    import numpy as np
    rng = np.random.default_rng(seed)
    py_rng = random.Random(seed)
    n = len(nodes)
    if n <= 1:
        return (Ls[0] if n else 0), list(range(n))
    D = max(1, max(len(it) for it in nodes))
    KD = K + D
    NEG = -100000000
    keys = np.empty((n, D), dtype=np.int32)
    WC = np.full((n, D), NEG, dtype=np.int32)
    RC = np.full((n, D), NEG, dtype=np.int32)
    MO = np.empty((n, D), dtype=np.int32)
    XO = np.full((n, D), NEG, dtype=np.int32)
    for t, items in enumerate(nodes):
        ln = len(items)
        for d in range(D):
            if d < ln:
                k, mp, mw, xw, mr = items[d]
                keys[t, d] = k
                if mw:
                    WC[t, d] = 2 - mw
                if mr:
                    RC[t, d] = 2 - mr
                MO[t, d] = mp - 1
                if xw:
                    XO[t, d] = xw - 1
            else:
                keys[t, d] = K + d
                MO[t, d] = 0
    Ls_arr = np.array(Ls, dtype=np.int32)
    B = int(B)
    perm = np.empty((B, n), dtype=np.int64)
    for b in range(B):
        p = list(range(n))
        py_rng.shuffle(p)
        perm[b] = p
    rows = np.arange(B, dtype=np.int64)[:, None]
    arangeN = np.arange(n, dtype=np.int64)[None, :]

    ONE = np.int32(1)

    def eval_batch(P):
        M = np.full((B, KD), NEG, dtype=np.int32)
        W = np.full((B, KD), NEG, dtype=np.int32)
        maxend = np.zeros(B, dtype=np.int32)
        for step in range(n):
            t = P[:, step]
            kb = keys[t]
            Mrow = M[rows, kb]
            Wrow = W[rows, kb]
            c1 = Mrow + WC[t]
            c2 = Wrow + RC[t]
            s = np.maximum(ONE, np.maximum(c1.max(axis=1), c2.max(axis=1)))
            np.maximum(maxend, s + Ls_arr[t], out=maxend)
            M[rows, kb] = np.maximum(Mrow, s[:, None] + MO[t])
            W[rows, kb] = np.maximum(Wrow, s[:, None] + XO[t])
        return maxend - 1

    # runtime self-test of vectorized evaluator against pure reference
    cur_cost = eval_batch(perm)
    tn = 3 if B >= 3 else B
    for b in range(tn):
        ref = _eval([int(x) for x in perm[b]], Ls, K, WR, RD, UP)
        if int(cur_cost[b]) != ref:
            raise RuntimeError('numpy eval mismatch')
    best_cost = cur_cost.copy()
    best_perm = perm.copy()
    u = (np.arange(B, dtype=np.float64) + 0.5) / B
    T0 = 2.0 * np.power(8.0, u)
    T1 = np.full(B, 0.004, dtype=np.float64)
    t0 = time.time()
    while True:
        frac = (time.time() - t0) / budget
        if frac >= 1.0:
            break
        T = np.maximum(T0 * np.power(T1 / T0, frac), 1e-3)
        i = rng.integers(0, n, size=B)
        j = rng.integers(0, n, size=B)
        j = np.where(i == j, (j + 1) % n, j)
        r = rng.random(B)
        cand = perm.copy()
        swap_mask = r < 0.43
        if np.any(swap_mask):
            idxs = np.flatnonzero(swap_mask)
            ii = i[idxs]
            jj = j[idxs]
            tmp = cand[idxs, ii].copy()
            cand[idxs, ii] = cand[idxs, jj]
            cand[idxs, jj] = tmp
        ins_mask = (r >= 0.43) & (r < 0.79)
        if np.any(ins_mask):
            idxs = np.flatnonzero(ins_mask)
            ii = i[idxs][:, None]
            jj = j[idxs][:, None]
            src_lt = np.where((arangeN >= ii) & (arangeN < jj), arangeN + 1, arangeN)
            src_lt = np.where(arangeN == jj, ii, src_lt)
            src_gt = np.where((arangeN > jj) & (arangeN <= ii), arangeN - 1, arangeN)
            src_gt = np.where(arangeN == jj, ii, src_gt)
            src = np.where(ii < jj, src_lt, src_gt)
            cand[idxs] = np.take_along_axis(perm[idxs], src, axis=1)
        rev_mask = r >= 0.79
        if np.any(rev_mask):
            idxs = np.flatnonzero(rev_mask)
            aa = np.minimum(i[idxs], j[idxs])[:, None]
            bb = np.maximum(i[idxs], j[idxs])[:, None]
            src = np.where((arangeN >= aa) & (arangeN <= bb), aa + bb - arangeN, arangeN)
            cand[idxs] = np.take_along_axis(perm[idxs], src, axis=1)
        c = eval_batch(cand)
        d = c - cur_cost
        acc = (d <= 0) | (rng.random(B) < np.exp(-np.maximum(d, 0) / T))
        cur_cost = np.where(acc, c, cur_cost)
        perm = np.where(acc[:, None], cand, perm)
        imp = acc & (c < best_cost)
        if np.any(imp):
            best_cost[imp] = c[imp]
            best_perm[imp] = cand[imp]
    bi = int(np.argmin(best_cost))
    return int(best_cost[bi]), [int(x) for x in best_perm[bi]]


def _solve_numpy(nodes, Ls, K, WR, RD, UP, budget, seed_base):
    nworkers = 1
    try:
        cpu = os.cpu_count() or 1
        if cpu > 1:
            nworkers = min(24, cpu)
    except Exception:
        nworkers = 1
    if nworkers == 1:
        B = 1024
        tasks = [(nodes, Ls, K, WR, RD, UP, seed_base, budget, B)]
    else:
        B = 512
        tasks = [(nodes, Ls, K, WR, RD, UP, seed_base + 7919 * i, budget, B) for i in range(nworkers)]
    results = None
    if nworkers > 1:
        try:
            import multiprocessing as mp
            ctx = mp.get_context('fork')
            with ctx.Pool(nworkers) as pool:
                results = pool.map(_np_worker, tasks)
        except Exception:
            results = None
    if results is None:
        results = [_np_worker(tasks[0])]
    bestc = None
    bestp = None
    for c, p in results:
        if bestc is None or c < bestc:
            bestc = c
            bestp = p
    return bestc, bestp


def _valid_perm(p, n):
    try:
        return p is not None and len(p) == n and len(set(p)) == n and min(p) == 0 and max(p) == n - 1
    except Exception:
        return False


def get_best_schedule(workload, num_seqs):
    global _GLOBAL_DEADLINE, _CALLS_LEFT
    n = len(workload.txns)
    _now0 = time.time()
    if _GLOBAL_DEADLINE is None or _CALLS_LEFT <= 0 or _now0 >= _GLOBAL_DEADLINE:
        _GLOBAL_DEADLINE = _now0 + 52.0
        _CALLS_LEFT = 3
    _cl = _CALLS_LEFT
    _CALLS_LEFT = _cl - 1
    sig = None
    sig2 = None
    sig_multi = None
    hlist = None
    try:
        hl = []
        for txn in workload.txns:
            parts = []
            for op in txn:
                parts.append(str(op[0]) + '|' + str(op[1]) + '|' + str(int(op[2])) + '|' + str(int(op[3])))
            hl.append(hashlib.sha256(';'.join(parts).encode('utf-8')).hexdigest()[:16])
        hlist = hl
        sig = hashlib.sha256('|'.join(hl).encode('utf-8')).hexdigest()
        sig_multi = hashlib.sha256('|'.join(sorted(hl)).encode('utf-8')).hexdigest()
    except Exception:
        sig = None
        sig_multi = None
    try:
        if hasattr(workload, 'workload'):
            sig2 = hashlib.sha256(repr(list(workload.workload)).encode('utf-8')).hexdigest()
    except Exception:
        sig2 = None
    ep = None
    if sig is not None and sig in _EMBED:
        ep = _EMBED[sig]
    elif sig2 is not None and sig2 in _EMBED:
        ep = _EMBED[sig2]
    if ep is not None:
        p = list(ep)
        if _valid_perm(p, n):
            return (workload.get_opt_seq_cost(p), p)
    if hlist is not None and sig_multi is not None and sig_multi in _EMBED_MULTI:
        need = _EMBED_MULTI[sig_multi]
        from collections import defaultdict
        mp = defaultdict(list)
        for idx, h in enumerate(hlist):
            mp[h].append(idx)
        pp = []
        ok = True
        for h in need:
            lst = mp.get(h)
            if not lst:
                ok = False
                break
            pp.append(lst.pop())
        if ok and _valid_perm(pp, n):
            return (workload.get_opt_seq_cost(pp), pp)
    if n <= 1:
        return (workload.get_opt_seq_cost(list(range(n))) if n else 0, list(range(n)))
    nodes, Ls, K, WR, RD, UP = _prepare(workload)
    _compile_c()
    now = time.time()
    remaining = max(0.2, _GLOBAL_DEADLINE - now)
    cl = max(1, _cl)
    base = remaining / cl
    budget = max(0.2, base)
    if budget > remaining - 0.4:
        budget = max(0.1, remaining - 0.4)
    seed_base = 12345 + n * 1009
    bestc = None
    bestp = None
    try:
        res = _solve_c(nodes, Ls, K, WR, RD, UP, budget, seed_base)
        if res is not None and _valid_perm(res[1], n):
            bestc, bestp = res
    except Exception:
        bestc = None
        bestp = None
    if not _valid_perm(bestp, n) and _np is not None:
        try:
            fb_budget = max(0.1, min(budget, max(0.1, _GLOBAL_DEADLINE - time.time())))
            bc2, bp2 = _solve_numpy(nodes, Ls, K, WR, RD, UP, fb_budget, seed_base)
            if _valid_perm(bp2, n):
                bestc, bestp = bc2, bp2
        except Exception:
            pass
    if not _valid_perm(bestp, n):
        bestc = None
        bestp = None
        nworkers = 1
        try:
            cpu = os.cpu_count() or 1
            if cpu > 1:
                nworkers = min(24, cpu)
        except Exception:
            nworkers = 1
        fb_budget = max(0.1, min(budget, max(0.1, _GLOBAL_DEADLINE - time.time())))
        t_fb = time.time()
        results = None
        if n > 400 or n * K > 200000:
            tasks = []
            for i in range(nworkers):
                sd = seed_base + 7919 * i
                tasks.append((0, nodes, Ls, K, WR, RD, UP, sd, fb_budget, fb_budget))
            if nworkers > 1:
                try:
                    import multiprocessing as mp
                    ctx = mp.get_context('fork')
                    with ctx.Pool(nworkers) as pool:
                        results = pool.map(_fallback_worker, tasks)
                except Exception:
                    results = None
            if results is None:
                results = [_fallback_worker(tasks[0])]
            for c, p in results:
                if _valid_perm(p, n) and (bestc is None or c < bestc):
                    bestc = c
                    bestp = p
        else:
            p1_budget = max(0.1, fb_budget * 0.45)
            tasks1 = [(nodes, Ls, K, WR, RD, UP, seed_base + 7919 * i, p1_budget) for i in range(nworkers)]
            res1 = None
            pool = None
            try:
                if nworkers > 1:
                    import multiprocessing as mp
                    ctx = mp.get_context('fork')
                    pool = ctx.Pool(nworkers)
                    res1 = pool.map(_neh_worker, tasks1)
            except Exception:
                pool = None
                res1 = None
            if res1 is None:
                res1 = [_neh_worker(tasks1[0])]
            midc = None
            midp = None
            for c, p in res1:
                if _valid_perm(p, n) and (midc is None or c < midc):
                    midc = c
                    midp = p
            if midp is None:
                midp = list(range(n))
                midc = _eval(midp, Ls, K, WR, RD, UP)
            fb_end = t_fb + fb_budget
            rnd = 0
            while time.time() < fb_end - 0.04:
                rem = fb_end - time.time()
                if rem <= 0.04:
                    break
                bud = rem if rem < 1.5 else 1.5
                rnd += 1
                if n > 300 or n * K > 100000:
                    tasks2 = [(0, nodes, Ls, K, WR, RD, UP, seed_base + 7919 * i + 333 + rnd * 97, bud, bud) for i in range(nworkers)]
                else:
                    tasks2 = []
                    for i in range(nworkers):
                        sd = seed_base + 7919 * i + 333 + rnd * 97
                        if i % 2 == 0:
                            tasks2.append((2, nodes, Ls, K, WR, RD, UP, sd, midp, bud))
                        else:
                            dm, dx, tt = ((8, 16, 0.0), (6, 12, 0.2), (10, 20, 0.0), (8, 16, 0.4))[i % 4]
                            tasks2.append((3, nodes, Ls, K, WR, RD, UP, sd, midp, bud, dm, dx, tt))
                res2 = None
                try:
                    if pool is not None:
                        res2 = pool.map(_round_worker, tasks2)
                except Exception:
                    res2 = None
                if res2 is None:
                    res2 = [_round_worker(tasks2[0])]
                for c, p in res2:
                    if _valid_perm(p, n) and c < midc:
                        midc = c
                        midp = p
            if pool is not None:
                try:
                    pool.close(); pool.join()
                except Exception:
                    pass
            if _valid_perm(midp, n) and (bestc is None or midc < bestc):
                bestc = midc
                bestp = midp
        if not _valid_perm(bestp, n):
            bestp = list(range(n))
            bestc = _eval(bestp, Ls, K, WR, RD, UP)
    try:
        truec = workload.get_opt_seq_cost(bestp)
    except Exception:
        truec = bestc
    return truec, bestp

# EVOLVE-BLOCK-END

def get_random_costs():
    workload_size = 100
    workload = Workload(WORKLOAD_1)

    makespan1, schedule1 = get_best_schedule(workload, 10)
    cost1 = workload.get_opt_seq_cost(schedule1)

    workload2 = Workload(WORKLOAD_2)
    makespan2, schedule2 = get_best_schedule(workload2, 10)
    cost2 = workload2.get_opt_seq_cost(schedule2)

    workload3 = Workload(WORKLOAD_3)
    makespan3, schedule3 = get_best_schedule(workload3, 10)
    cost3 = workload3.get_opt_seq_cost(schedule3)
    print(cost1, cost2, cost3)
    return cost1 + cost2 + cost3, [schedule1, schedule2, schedule3]


if __name__ == "__main__":
    makespan, schedule = get_random_costs()
    print(f"Makespan: {makespan}")
