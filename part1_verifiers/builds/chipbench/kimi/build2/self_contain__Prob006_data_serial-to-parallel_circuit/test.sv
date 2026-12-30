`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst_n,valid_a,data_a;wire ready_a,valid_b,rready_a,rvalid_b;wire [5:0] data_b,rdata_b;integer errors=0,samples=0,i;
    RefModule refm(.*,.ready_a(rready_a),.valid_b(rvalid_b),.data_b(rdata_b));TopModule dut(.*);
    initial begin rst_n=0;valid_a=0;data_a=0;#2;@(negedge clk);rst_n=1;
        repeat(800)begin @(negedge clk);valid_a=$urandom_range(0,3)!=0;data_a=$urandom;end #1 rst_n=0;#2;@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if({ready_a,valid_b,data_b}!=={rready_a,rvalid_b,rdata_b})errors=errors+1;end
    always @(negedge rst_n)begin #1;samples=samples+1;if({ready_a,valid_b,data_b}!=={rready_a,rvalid_b,rdata_b})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
