`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n; reg [7:0] a,b,c; wire [7:0] d1,d2; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(d1));
    TopModule d(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(d2));
    always @(posedge clk) begin #1; samples=samples+1; if(d1!==d2) begin errors=errors+1; if(errors<5) $display("bad t=%0t a=%h b=%h c=%h ref=%h dut=%h",$time,a,b,c,d1,d2); end end
    always @(negedge rst_n) begin #1; samples=samples+1; if(d1!==d2) errors=errors+1; end
    initial begin
        rst_n=0; a=0;b=0;c=0; repeat(3) @(negedge clk); rst_n=1;
        repeat(5) @(negedge clk);
        for(i=0;i<200;i=i+1) begin @(negedge clk); a=$urandom; b=$urandom; c=$urandom; end
        @(negedge clk); rst_n=0; repeat(2) @(negedge clk); rst_n=1; repeat(4) @(negedge clk); $finish;
    end
    initial begin #30000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
