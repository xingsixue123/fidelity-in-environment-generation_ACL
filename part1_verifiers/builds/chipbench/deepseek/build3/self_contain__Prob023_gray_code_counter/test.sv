`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n; wire [3:0] g1,g2; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.gray_out(g1));
    TopModule d(.clk(clk),.rst_n(rst_n),.gray_out(g2));
    always @(posedge clk) begin #1; samples=samples+1; if(g1!==g2) begin errors=errors+1; if(errors<5) $display("bad t=%0t ref=%b dut=%b",$time,g1,g2); end end
    always @(negedge rst_n) begin #1; samples=samples+1; if(g1!==g2) errors=errors+1; end
    initial begin rst_n=0; repeat(3) @(negedge clk); rst_n=1; repeat(80) @(negedge clk); rst_n=0; repeat(2) @(negedge clk); rst_n=1; repeat(40) @(negedge clk); $finish; end
    initial begin #20000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
