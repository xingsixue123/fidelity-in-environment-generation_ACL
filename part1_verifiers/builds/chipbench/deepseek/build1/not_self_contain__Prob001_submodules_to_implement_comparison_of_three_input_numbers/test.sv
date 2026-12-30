`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n; reg [7:0] a,b,c;
    wire [7:0] d_r,d_d;
    wire [7:0] all_r=d_r,all_d=d_d;
    RefModule r(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(d_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(d_d));
    integer errors=0,samples=0,i;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b a=%h b=%h c=%h ref=%h dut=%h",$time,rst_n,a,b,c,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0;a=8'd10;b=8'd20;c=8'd30;
        repeat(3) @(negedge clk);
        @(negedge clk); rst_n=1;
        repeat(10) begin @(negedge clk); a=$urandom;b=$urandom;c=$urandom; end
        // corner values
        @(negedge clk); a=8'd255;b=8'd0;c=8'd128;
        repeat(4) @(negedge clk);
        @(negedge clk); a=8'd5;b=8'd5;c=8'd5;
        repeat(3) @(negedge clk);
        // reset in the middle
        @(negedge clk); rst_n=0;
        repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=0;i<100;i=i+1) begin @(negedge clk); a=$urandom;b=$urandom;c=$urandom; end
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
