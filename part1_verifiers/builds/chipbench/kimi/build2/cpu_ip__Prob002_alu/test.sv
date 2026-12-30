`timescale 1ns/1ps
module tb;
    logic clk=0; always #5 clk=~clk;
    logic [31:0] SrcA,SrcB; logic [3:0] Operation;
    wire [31:0] ALUResult,rALUResult; integer errors=0,samples=0,i,j;
    RefModule refm(.*,.ALUResult(rALUResult));
    TopModule dut(.*);
    initial begin SrcA=0;SrcB=0;Operation=0;
        for(i=0;i<16;i=i+1) begin
            @(negedge clk); Operation=i; SrcA=32'h80000000;SrcB=31;
            for(j=0;j<20;j=j+1) begin @(negedge clk); SrcA=$urandom;SrcB=$urandom; end
        end
        repeat(500) begin @(negedge clk);SrcA=$urandom;SrcB=$urandom;Operation=$urandom;end
        @(negedge clk);$finish;
    end
    always @(posedge clk) begin #1;samples=samples+1;if(ALUResult!==rALUResult)errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #30000;$display("TIMEOUT");$finish;end
endmodule
