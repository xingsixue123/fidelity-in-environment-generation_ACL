`timescale 1ns/1ps
module tb;
    logic clk=0;always #5 clk=~clk;
    logic [8:0] Cur_PC;logic [31:0] Imm,AluResult;logic JalrSel,Branch;
    wire [31:0] PC_Imm,PC_Four,BrPC,rPC_Imm,rPC_Four,rBrPC;wire PcSel,rPcSel;
    integer errors=0,samples=0,i;
    RefModule refm(.*,.PC_Imm(rPC_Imm),.PC_Four(rPC_Four),.BrPC(rBrPC),.PcSel(rPcSel));TopModule dut(.*);
    initial begin Cur_PC=0;Imm=0;AluResult=0;JalrSel=0;Branch=0;
        for(i=0;i<4;i=i+1)begin @(negedge clk);JalrSel=i[1];Branch=i[0];AluResult=0;end
        repeat(600)begin @(negedge clk);Cur_PC=$urandom;Imm=$urandom;AluResult=$urandom;JalrSel=$urandom;Branch=$urandom;end
        @(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if({PC_Imm,PC_Four,BrPC,PcSel}!=={rPC_Imm,rPC_Four,rBrPC,rPcSel})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #30000;$display("TIMEOUT");$finish;end
endmodule
