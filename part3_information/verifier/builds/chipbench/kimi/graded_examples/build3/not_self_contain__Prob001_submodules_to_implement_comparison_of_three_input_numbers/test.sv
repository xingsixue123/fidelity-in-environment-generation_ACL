`timescale 1ns/1ps
module slave_mod(input clk,input rst_n,input [7:0] a,input [7:0] b,output reg [7:0] c_out);
always @(posedge clk or negedge rst_n) if(!rst_n)c_out<=0;else c_out<=(a<b)?a:b;
endmodule
module tb;
reg rst_n; reg [7:0] a,b,c;
wire [7:0] d_ref,d_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.rst_n(rst_n),.a(a),.b(b),.c(c),.clk(clk),.d(d_ref));
TopModule dut(.rst_n(rst_n),.a(a),.b(b),.c(c),.clk(clk),.d(d_dut));
task sample;begin #1;samples=samples+1;if({d_ref} !== {d_dut}) errors=errors+1;end endtask
task tick;begin @(posedge clk);sample;end endtask
initial begin
  rst_n=0;
  #2 sample;
  repeat(2) tick;
  @(negedge clk); rst_n=1;
  for(i=0;i<1000;i=i+1) begin rst_n=1; a=$urandom; b=$urandom; c=$urandom; tick; @(negedge clk); end
  rst_n=0; #1 sample;
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
