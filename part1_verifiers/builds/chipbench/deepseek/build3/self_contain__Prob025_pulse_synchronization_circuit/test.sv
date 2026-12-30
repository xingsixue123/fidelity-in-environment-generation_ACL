`timescale 1ns/1ps
module tb;
    reg clk_fast=0, clk_slow=0;
    always #5 clk_fast=~clk_fast;
    always #50 clk_slow=~clk_slow;
    reg rst_n,data_in; wire o1,o2; integer errors=0,samples=0,i;
    RefModule r(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(o1));
    TopModule d(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(o2));
    always @(posedge clk_slow) begin #1; samples=samples+1; if(o1!==o2) begin errors=errors+1; if(errors<5) $display("bad t=%0t ref=%b dut=%b",$time,o1,o2); end end
    always @(negedge rst_n) begin #1; samples=samples+1; if(o1!==o2) errors=errors+1; end
    initial begin
        rst_n=0; data_in=0; repeat(3) @(negedge clk_slow); rst_n=1;
        repeat(4) @(negedge clk_fast); data_in=1; @(negedge clk_fast); data_in=0;
        repeat(25) @(negedge clk_slow);
        repeat(4) @(negedge clk_fast); data_in=1; @(negedge clk_fast); data_in=0;
        repeat(25) @(negedge clk_slow);
        for(i=0;i<4;i=i+1) begin repeat(7) @(negedge clk_fast); data_in=1; @(negedge clk_fast); data_in=0; repeat(18) @(negedge clk_slow); end
        repeat(10) @(negedge clk_slow); $finish;
    end
    initial begin #60000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
