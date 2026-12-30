`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n; wire [5:0] s1,s2,m1,m2; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.second(s1),.minute(m1));
    TopModule d(.clk(clk),.rst_n(rst_n),.second(s2),.minute(m2));
    always @(posedge clk) begin #1; samples=samples+1; if({s1,m1}!=={s2,m2}) begin errors=errors+1; if(errors<5) $display("bad t=%0t ref=%0d:%0d dut=%0d:%0d",$time,m1,s1,m2,s2); end end
    always @(negedge rst_n) begin #1; samples=samples+1; if({s1,m1}!=={s2,m2}) errors=errors+1; end
    initial begin rst_n=0; repeat(3) @(negedge clk); rst_n=1; repeat(3800) @(negedge clk); rst_n=0; repeat(2) @(negedge clk); rst_n=1; repeat(70) @(negedge clk); $finish; end
    initial begin #100000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
