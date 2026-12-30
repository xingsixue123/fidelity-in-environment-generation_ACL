`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n; reg [3:0] mul_a,mul_b; wire [7:0] p1,p2; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(p1));
    TopModule d(.clk(clk),.rst_n(rst_n),.mul_a(mul_a),.mul_b(mul_b),.mul_out(p2));
    always @(posedge clk) begin #1; samples=samples+1; if(p1!==p2) begin errors=errors+1; if(errors<5) $display("bad t=%0t ref=%h dut=%h",$time,p1,p2); end end
    always @(negedge rst_n) begin #1; samples=samples+1; if(p1!==p2) errors=errors+1; end
    initial begin rst_n=0; mul_a=0; mul_b=0; repeat(3) @(negedge clk); rst_n=1; for(i=0;i<80;i=i+1) begin @(negedge clk); mul_a=$urandom; mul_b=$urandom; end repeat(4) @(negedge clk); $finish; end
    initial begin #20000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
