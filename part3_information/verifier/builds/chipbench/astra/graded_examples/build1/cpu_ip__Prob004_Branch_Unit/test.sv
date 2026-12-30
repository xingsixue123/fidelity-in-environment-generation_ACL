`timescale 1ns/1ps
module tb;
reg [8:0] Cur_PC=0;
reg [31:0] Imm=0;
reg JalrSel=0;
reg Branch=0;
reg [31:0] AluResult=0;
wire [31:0] PC_Imm_ref, PC_Imm_dut;
wire [31:0] PC_Four_ref, PC_Four_dut;
wire [31:0] BrPC_ref, BrPC_dut;
wire PcSel_ref, PcSel_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_ref), .PC_Four(PC_Four_ref), .BrPC(BrPC_ref), .PcSel(PcSel_ref));
TopModule  candidate (.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_dut), .PC_Four(PC_Four_dut), .BrPC(BrPC_dut), .PcSel(PcSel_dut));

task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((PC_Imm_ref !== PC_Imm_dut) || (PC_Four_ref !== PC_Four_dut) || (BrPC_ref !== BrPC_dut) || (PcSel_ref !== PcSel_dut)) begin
       if(errors<5) $display("Mismatch at %0t", $time);
       errors=errors+1;
     end
   end
 end
endtask

initial begin
checking=1;
for(i=0;i<512;i=i+1) for(j=0;j<8;j=j+1) begin
 Cur_PC=i;{JalrSel,Branch}=j>>1;AluResult={random_word()>>1,1'b0};AluResult[0]=j%2;Imm=random_word();#2;check;
end
repeat(2000) begin Cur_PC=random_word();Imm=random_word();JalrSel=random_word();Branch=random_word();AluResult=random_word();#2;check;end
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

