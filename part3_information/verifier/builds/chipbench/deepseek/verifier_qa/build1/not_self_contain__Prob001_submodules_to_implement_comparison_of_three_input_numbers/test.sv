`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n; reg [7:0] a,b,c; wire [7:0] rr,dd;
    integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(rr));
    TopModule d(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(dd));
    task chk; begin samples=samples+1; if(rr !== (rr ^ dd ^ rr)) begin if(errors==0) $display("First mismatch at %0t ref=%h dut=%h",$time,rr,dd); errors=errors+1; end end endtask
    initial begin
        rst_n=0; a=0;b=0;c=0;
        repeat(3) @(negedge clk);
        rst_n=1;
        for(i=0;i<300;i=i+1) begin
            @(negedge clk); a=$urandom; b=$urandom; c=$urandom;
            @(posedge clk); #1; chk;
        end
        // asynchronous reset in the middle
        @(negedge clk); rst_n=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst_n=1;
        for(i=0;i<100;i=i+1) begin
            @(negedge clk); a=$urandom; b=$urandom; c=$urandom;
            @(posedge clk); #1; chk;
        end
        $finish;
    end
    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
