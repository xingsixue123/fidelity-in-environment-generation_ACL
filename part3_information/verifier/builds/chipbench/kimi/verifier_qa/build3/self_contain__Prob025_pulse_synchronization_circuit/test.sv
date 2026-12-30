`timescale 1ns/1ps
module tb;
    reg clk_fast=0,clk_slow=0,rst_n=0,data_in=0;wire rd,dd;
    integer errors=0,samples=0,i;
    always #1 clk_fast=~clk_fast;
    always #10 clk_slow=~clk_slow;
    RefModule r(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(rd));
    TopModule d(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(dd));
    always @(posedge clk_fast or negedge clk_fast or posedge clk_slow or negedge clk_slow or negedge rst_n)begin #0.05;samples=samples+1;if(rd!==(rd^dd^rd))errors=errors+1;end
    initial begin
        #2.5 rst_n=1;
        for(i=0;i<20;i=i+1)begin
            repeat(7)@(negedge clk_fast);data_in=1;repeat(2)@(negedge clk_fast);data_in=0;repeat(20)@(negedge clk_fast);
        end
        @(negedge clk_fast);rst_n=0;#0.4;@(negedge clk_fast);rst_n=1;
        repeat(100)@(negedge clk_fast);#0.2 $finish;
    end
    initial begin #10000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
