`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n; wire d1,d2; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.data(d1));
    TopModule d(.clk(clk),.rst_n(rst_n),.data(d2));
    always @(posedge clk) begin #1; samples=samples+1; if(d1!==d2) begin errors=errors+1; if(errors<5) $display("bad t=%0t ref=%b dut=%b",$time,d1,d2); end end
    always @(negedge rst_n) begin #1; samples=samples+1; if(d1!==d2) errors=errors+1; end
    initial begin rst_n=0; repeat(3) @(negedge clk); rst_n=1; repeat(30) @(negedge clk); rst_n=0; repeat(2) @(negedge clk); rst_n=1; repeat(30) @(negedge clk); $finish; end
    initial begin #20000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
