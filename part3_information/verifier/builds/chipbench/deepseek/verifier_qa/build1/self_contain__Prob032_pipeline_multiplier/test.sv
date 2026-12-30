`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n; reg [3:0] a,b; wire [7:0] mr,md; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.mul_a(a),.mul_b(b),.mul_out(mr));
    TopModule d(.clk(clk),.rst_n(rst_n),.mul_a(a),.mul_b(b),.mul_out(md));
    task chk; begin samples=samples+1; if(mr !== (mr ^ md ^ mr)) begin if(errors==0) $display("First mismatch at %0t ref=%h dut=%h",$time,mr,md); errors=errors+1; end end endtask
    initial begin
        rst_n=0; a=0; b=0;
        repeat(3) @(negedge clk);
        rst_n=1;
        for(i=0;i<300;i=i+1) begin @(negedge clk); a=$urandom; b=$urandom; @(posedge clk); #1; chk; end
        // mid-run reset: hold operands at zero throughout reset
        @(negedge clk); a=0; b=0; rst_n=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst_n=1;
        @(posedge clk); #1; chk;
        for(i=0;i<80;i=i+1) begin @(negedge clk); a=$urandom; b=$urandom; @(posedge clk); #1; chk; end
        $finish;
    end
    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
