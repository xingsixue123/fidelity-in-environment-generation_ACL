`timescale 1ns/1ps
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0,vld_in=0;reg[7:0]A=0,B=0;wire[15:0]lcm_out,rlcm_out;wire[7:0]mcd_out,rmcd_out;wire vld_out,rvld_out;
 integer errors=0,samples=0,i;
 RefModule refm(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(rlcm_out),.mcd_out(rmcd_out),.vld_out(rvld_out));TopModule dut(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_out),.mcd_out(mcd_out),.vld_out(vld_out));
 always @(negedge clk)begin samples=samples+1;if({lcm_out,mcd_out,vld_out}!=={rlcm_out,rmcd_out,rvld_out})errors=errors+1;end
 task run(input[7:0]x,input[7:0]y);begin
  @(posedge clk);A<=x;B<=y;vld_in<=1;@(posedge clk);vld_in<=0;
  wait(rvld_out===1);@(posedge clk);
 end endtask
 initial begin
  repeat(2)@(posedge clk);@(posedge clk);rst_n<=1;
  run(0,0);run(0,17);run(19,0);run(1,1);run(255,1);run(255,255);run(12,18);run(240,180);
  for(i=0;i<30;i=i+1)run($urandom,$urandom);
  @(posedge clk);rst_n<=0;repeat(2)@(posedge clk);rst_n<=1;run(7,11);
  repeat(3)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#300000;$display("TIMEOUT");$finish;end
endmodule
