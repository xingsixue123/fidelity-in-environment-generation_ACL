`timescale 1ns/1ps
module tb;
reg tb_clk=0; initial forever #5 tb_clk=~tb_clk;
reg [8:0] Cur_PC;
reg [31:0] Imm;
reg [31:0] AluResult;
reg  JalrSel;
reg  Branch;
wire [31:0] PC_Imm_ref, PC_Imm_dut;
wire [31:0] PC_Four_ref, PC_Four_dut;
wire [31:0] BrPC_ref, BrPC_dut;
wire  PcSel_ref, PcSel_dut;
RefModule ref_inst(.Cur_PC(Cur_PC),.Imm(Imm),.AluResult(AluResult),.JalrSel(JalrSel),.Branch(Branch),.PC_Imm(PC_Imm_ref),.PC_Four(PC_Four_ref),.BrPC(BrPC_ref),.PcSel(PcSel_ref));
TopModule dut_inst(.Cur_PC(Cur_PC),.Imm(Imm),.AluResult(AluResult),.JalrSel(JalrSel),.Branch(Branch),.PC_Imm(PC_Imm_dut),.PC_Four(PC_Four_dut),.BrPC(BrPC_dut),.PcSel(PcSel_dut));
integer errors=0,samples=0;
always @(posedge tb_clk or negedge tb_clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({PC_Imm_ref,PC_Four_ref,BrPC_ref,PcSel_ref} !== {PC_Imm_dut,PC_Four_dut,BrPC_dut,PcSel_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{PC_Imm_ref,PC_Four_ref,BrPC_ref,PcSel_ref},{PC_Imm_dut,PC_Four_dut,BrPC_dut,PcSel_dut}); end end
end
integer step;
initial begin
 Cur_PC=0;
 Imm=0;
 AluResult=0;
 JalrSel=0;
 Branch=0;
 #17;
 for(step=0;step<1200;step=step+1) begin
 @(negedge tb_clk);
 Cur_PC=$urandom;
 Imm=$urandom;
 AluResult=$urandom;
 JalrSel=$urandom;
 Branch=$urandom;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
