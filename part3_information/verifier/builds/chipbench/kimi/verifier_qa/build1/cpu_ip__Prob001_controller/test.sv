`timescale 1ns/1ps
module tb;
reg[6:0]Opcode;wire ar,mtr,rwr,mrr,mwr,br,jr;wire[1:0]aor,rwr2;wire ad,mtd,rwd,mrd,mwd,bd,jd;wire[1:0]aod,rwd2;integer errors=0,samples=0,i;
RefModule refm(Opcode,ar,mtr,rwr,mrr,mwr,aor,br,jr,rwr2);TopModule dut(Opcode,ad,mtd,rwd,mrd,mwd,aod,bd,jd,rwd2);
initial begin for(i=0;i<2000;i=i+1)begin Opcode=(i<128)?i:$urandom;#1;samples=samples+1;if({ar,mtr,rwr,mrr,mwr,aor,br,jr,rwr2}!=={ad,mtd,rwd,mrd,mwd,aod,bd,jd,rwd2})errors=errors+1;end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
