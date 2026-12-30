`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst,signed_div_i;logic [31:0] opdata1_i,opdata2_i;logic start_i,annul_i;wire [63:0] result_o,rresult_o;wire ready_o,rready_o;integer errors=0,samples=0,i;
    RefModule refm(.*,.result_o(rresult_o),.ready_o(rready_o));TopModule dut(.*);
    task divide(input logic s,input [31:0] a,input [31:0] b);begin
        @(negedge clk);signed_div_i=s;opdata1_i=a;opdata2_i=b;start_i=1;annul_i=0;
        while(!rready_o)@(negedge clk);@(negedge clk);start_i=0;@(negedge clk);
    end endtask
    initial begin rst=1;signed_div_i=0;opdata1_i=0;opdata2_i=0;start_i=0;annul_i=0;repeat(2)@(negedge clk);rst=0;
        divide(0,100,7);divide(1,-100,7);divide(1,100,-7);divide(1,-100,-7);divide(0,32'hffffffff,3);divide(0,9,0);divide(1,32'h80000000,-1);
        for(i=0;i<12;i=i+1)divide($urandom,$urandom,$urandom);
        @(negedge clk);opdata1_i=1000;opdata2_i=9;start_i=1;repeat(8)@(negedge clk);annul_i=1;@(negedge clk);annul_i=0;start_i=0;repeat(3)@(negedge clk);
        divide(0,77,5);@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if({result_o,ready_o}!=={rresult_o,rready_o})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #100000;$display("TIMEOUT");$finish;end
endmodule
