`timescale 1ns/1ps
module tb;

integer errors=0, samples=0;
integer i,j,k;
reg [31:0] random_state=32'h91e10da5;
function [31:0] rnd;
 begin
 random_state=random_state^(random_state<<13);
 random_state=random_state^(random_state>>17);
 random_state=random_state^(random_state<<5);
 rnd=random_state;
 end
endfunction
function [31:0] edge32(input integer n);
 begin case(n)
 0:edge32=0; 1:edge32=1; 2:edge32=32'hffffffff; 3:edge32=32'h80000000;
 4:edge32=32'h7fffffff; 5:edge32=32'h80000001; 6:edge32=32'hfffffffe;
 7:edge32=31; 8:edge32=32; 9:edge32=33; 10:edge32=32'haaaaaaaa; default:edge32=32'h55555555;
 endcase end
endfunction
reg [9-1:0] Cur_PC=0;
reg [32-1:0] Imm=0;
reg JalrSel=0;
reg Branch=0;
reg [32-1:0] AluResult=0;
wire [32-1:0] PC_Imm_ref, PC_Imm_dut;
wire [32-1:0] PC_Four_ref, PC_Four_dut;
wire [32-1:0] BrPC_ref, BrPC_dut;
wire PcSel_ref, PcSel_dut;
RefModule  reference(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(PC_Imm_ref),.PC_Four(PC_Four_ref),.BrPC(BrPC_ref),.PcSel(PcSel_ref));
TopModule  dut(.Cur_PC(Cur_PC),.Imm(Imm),.JalrSel(JalrSel),.Branch(Branch),.AluResult(AluResult),.PC_Imm(PC_Imm_dut),.PC_Four(PC_Four_dut),.BrPC(BrPC_dut),.PcSel(PcSel_dut));

task check; reg bad; begin bad=0; samples=samples+1;
if((1) && ((^(PC_Imm_ref) === 1'bx) || (PC_Imm_dut !== PC_Imm_ref))) begin bad=1; if(errors<8) $display("t=%0t PC_Imm: got=%h expected=%h",$time,PC_Imm_dut,PC_Imm_ref); end
if((1) && ((^(PC_Four_ref) === 1'bx) || (PC_Four_dut !== PC_Four_ref))) begin bad=1; if(errors<8) $display("t=%0t PC_Four: got=%h expected=%h",$time,PC_Four_dut,PC_Four_ref); end
if((1) && ((^(BrPC_ref) === 1'bx) || (BrPC_dut !== BrPC_ref))) begin bad=1; if(errors<8) $display("t=%0t BrPC: got=%h expected=%h",$time,BrPC_dut,BrPC_ref); end
if((1) && ((^(PcSel_ref) === 1'bx) || (PcSel_dut !== PcSel_ref))) begin bad=1; if(errors<8) $display("t=%0t PcSel: got=%h expected=%h",$time,PcSel_dut,PcSel_ref); end
if(bad) errors=errors+1; end endtask
task sample; begin #2; check; end endtask
initial begin
#1; Cur_PC='1; Imm='1; JalrSel='1; Branch='1; AluResult='1; #1; Cur_PC=0; Imm=0; JalrSel=0; Branch=0; AluResult=0; #1; 
for(i=0;i<512;i=i+1) for(j=0;j<8;j=j+1) begin
 Cur_PC=i; {JalrSel,Branch}=j>>1; AluResult=(32'hffff00a0|(j&1)); Imm=edge32(i%12); sample;
end
repeat(2000) begin Cur_PC=rnd(); Imm=rnd(); JalrSel=rnd(); Branch=rnd(); AluResult=rnd(); sample; end

#2; $finish; end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
