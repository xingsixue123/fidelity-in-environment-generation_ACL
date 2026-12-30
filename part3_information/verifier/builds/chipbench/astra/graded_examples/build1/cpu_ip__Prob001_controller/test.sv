`timescale 1ns/1ps
module tb;
reg [6:0] Opcode=0;
wire ALUSrc_ref, ALUSrc_dut;
wire MemtoReg_ref, MemtoReg_dut;
wire RegWrite_ref, RegWrite_dut;
wire MemRead_ref, MemRead_dut;
wire MemWrite_ref, MemWrite_dut;
wire [1:0] ALUOp_ref, ALUOp_dut;
wire Branch_ref, Branch_dut;
wire JalrSel_ref, JalrSel_dut;
wire [1:0] RWSel_ref, RWSel_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.Opcode(Opcode), .ALUSrc(ALUSrc_ref), .MemtoReg(MemtoReg_ref), .RegWrite(RegWrite_ref), .MemRead(MemRead_ref), .MemWrite(MemWrite_ref), .ALUOp(ALUOp_ref), .Branch(Branch_ref), .JalrSel(JalrSel_ref), .RWSel(RWSel_ref));
TopModule  candidate (.Opcode(Opcode), .ALUSrc(ALUSrc_dut), .MemtoReg(MemtoReg_dut), .RegWrite(RegWrite_dut), .MemRead(MemRead_dut), .MemWrite(MemWrite_dut), .ALUOp(ALUOp_dut), .Branch(Branch_dut), .JalrSel(JalrSel_dut), .RWSel(RWSel_dut));

task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((ALUSrc_ref !== ALUSrc_dut) || (MemtoReg_ref !== MemtoReg_dut) || (RegWrite_ref !== RegWrite_dut) || (MemRead_ref !== MemRead_dut) || (MemWrite_ref !== MemWrite_dut) || (ALUOp_ref !== ALUOp_dut) || (Branch_ref !== Branch_dut) || (JalrSel_ref !== JalrSel_dut) || (RWSel_ref !== RWSel_dut)) begin
       if(errors<5) $display("Mismatch at %0t", $time);
       errors=errors+1;
     end
   end
 end
endtask

initial begin
checking=1;
for(i=0;i<128;i=i+1) begin Opcode=i;#2;check;end
repeat(500) begin Opcode=random_word();#2;check;end
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

