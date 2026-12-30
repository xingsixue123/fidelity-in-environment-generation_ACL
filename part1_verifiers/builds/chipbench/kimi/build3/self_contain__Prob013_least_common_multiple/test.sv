`timescale 1ps/1ps
module tb;
  logic clk=0,rst_n,vld_in;logic[7:0]A,B;wire[15:0]lcm_out,rlcm_out;wire[7:0]mcd_out,rmcd_out;wire vld_out,rvld_out;integer errors=0,samples=0,k,j;
  always #5 clk=~clk;RefModule refm(clk,rst_n,A,B,vld_in,lcm_out,mcd_out,vld_out);
  TopModule dut(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(rlcm_out),.mcd_out(rmcd_out),.vld_out(rvld_out));
  always@(posedge clk or negedge rst_n)begin#1;samples=samples+1;if({lcm_out,mcd_out,vld_out}!=={rlcm_out,rmcd_out,rvld_out})errors=errors+1;end
  task compute(input[7:0]a,b);begin@(negedge clk);A=a;B=b;vld_in=1;@(negedge clk);vld_in=0;wait(vld_out===1);@(negedge clk);end endtask
  initial begin rst_n=0;A=0;B=0;vld_in=0;@(negedge clk);rst_n=1;
    compute(12,18);compute(255,255);compute(0,17);compute(19,0);compute(0,0);compute(1,255);compute(240,168);
    for(k=0;k<25;k=k+1)compute($urandom,$urandom);
    $finish;end
  initial begin#200000;$display("TIMEOUT");$finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
