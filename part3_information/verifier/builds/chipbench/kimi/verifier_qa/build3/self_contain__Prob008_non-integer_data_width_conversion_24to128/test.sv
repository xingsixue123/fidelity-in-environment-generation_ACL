`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0,valid_in=0;
    reg [23:0] data_in=0;
    wire rv,dv;
    wire [127:0] rd,dd;
    integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(rv),.data_out(rd));
    TopModule d(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(dv),.data_out(dd));
    always @(posedge clk or negedge clk or negedge rst_n)begin #1;samples=samples+1;if({rv,rd}!==({rv,rd}^{dv,dd}^{rv,rd}))errors=errors+1;end
    initial begin
        #7 rst_n=1;
        for(i=0;i<1200;i=i+1)begin @(negedge clk);valid_in=$urandom_range(0,3)!=0;data_in=$urandom;end
        @(negedge clk);rst_n=0;#2;@(negedge clk);rst_n=1;
        repeat(100)begin @(negedge clk);valid_in=1;data_in=$urandom;end
        #2 $finish;
    end
    initial begin #40000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
