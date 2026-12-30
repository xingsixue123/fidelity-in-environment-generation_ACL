`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,set; reg [3:0] set_num; wire z1,z2; wire [3:0] n1,n2; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(z1),.number(n1));
    TopModule d(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(z2),.number(n2));
    always @(posedge clk) begin #1; samples=samples+1; if({z1,n1}!=={z2,n2}) begin errors=errors+1; if(errors<5) $display("bad t=%0t set=%b sn=%h ref=%b%h dut=%b%h",$time,set,set_num,z1,n1,z2,n2); end end
    always @(negedge rst_n) begin #1; samples=samples+1; if({z1,n1}!=={z2,n2}) errors=errors+1; end
    initial begin
        rst_n=0; set=0; set_num=0; repeat(3) @(negedge clk); rst_n=1; repeat(3) @(negedge clk);
        @(negedge clk); set=1; set_num=4'hA; @(negedge clk); set=0;
        repeat(25) @(negedge clk);
        for(i=0;i<120;i=i+1) begin @(negedge clk); set=$urandom; set_num=$urandom; end
        @(negedge clk); rst_n=0; repeat(2) @(negedge clk); rst_n=1; repeat(4) @(negedge clk); $finish;
    end
    initial begin #30000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
