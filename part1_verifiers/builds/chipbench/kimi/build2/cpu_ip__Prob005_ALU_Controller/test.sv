`timescale 1ns/1ps
module tb;
    logic clk=0;always #5 clk=~clk;logic [1:0] ALUOp;logic [6:0] Funct7;logic [2:0] Funct3;wire [3:0] Operation,rOperation;
    integer errors=0,samples=0,a,f,s;
    RefModule refm(.*,.Operation(rOperation));TopModule dut(.*);
    initial begin ALUOp=0;Funct7=0;Funct3=0;
        for(a=0;a<4;a=a+1)for(s=0;s<8;s=s+1)for(f=0;f<128;f=f+1)begin @(negedge clk);ALUOp=a;Funct3=s;Funct7=f;end
        @(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if(Operation!==rOperation)errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #100000;$display("TIMEOUT");$finish;end
endmodule
