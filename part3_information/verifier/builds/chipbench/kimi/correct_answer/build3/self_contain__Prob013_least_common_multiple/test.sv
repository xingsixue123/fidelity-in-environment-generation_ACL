`timescale 1ns/1ps
module tb;
  reg clk=0;always #5 clk=~clk;reg rst_n,vld_in;reg[7:0]A,B;wire[15:0]lcm_out,rlcm_out;wire[7:0]mcd_out,rmcd_out;wire vld_out,rvld_out;integer errors=0,samples=0,i,guard;
  RefModule refdut(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(rlcm_out),.mcd_out(rmcd_out),.vld_out(rvld_out));TopModule dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if({lcm_out,mcd_out,vld_out}!=={rlcm_out,rmcd_out,rvld_out})errors=errors+1;end endtask
  task compute(input[7:0]aa,input[7:0]bb);begin @(negedge clk);A=aa;B=bb;vld_in=1;tick;@(negedge clk);vld_in=0;guard=0;while(!rvld_out&&guard<400)begin A=$urandom;B=$urandom;tick;guard=guard+1;end tick;end endtask
  initial begin rst_n=0;vld_in=0;A=0;B=0;#1;samples=samples+1;if({lcm_out,mcd_out,vld_out}!=={rlcm_out,rmcd_out,rvld_out})errors=errors+1;tick;rst_n=1;
    compute(12,18);compute(255,1);compute(0,0);compute(0,17);compute(23,0);compute(255,255);compute(200,150);
    for(i=0;i<8;i=i+1)compute($urandom,$urandom);
    for(i=0;i<100;i=i+1)begin vld_in=$urandom;A=$urandom;B=$urandom;tick;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
