`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0;
    reg [7:0] a=0,b=0,c=0;
    wire [7:0] rd,dd;
    integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(rd));
    TopModule d(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(dd));
    always @(posedge clk or negedge clk or negedge rst_n)begin #1;samples=samples+1;if(rd!==(rd^dd^rd))errors=errors+1;end
    initial begin
        #7 rst_n=1;
        for(i=0;i<500;i=i+1)begin
            @(negedge clk);a=$urandom;b=$urandom;c=$urandom;
            if(i%37==0)begin a=8'hff;b=0;c=8'h80;end
        end
        @(negedge clk);rst_n=0;#2;@(negedge clk);rst_n=1;
        repeat(30)begin @(negedge clk);a=$urandom;b=$urandom;c=$urandom;end
        #2 $finish;
    end
    initial begin #20000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
