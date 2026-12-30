`timescale 1ns/1ps
module tb;
logic clk;
logic rst_n;
logic [7:0] data_in;
logic valid_a;
logic ready_b;
logic ready_a_ref;
logic valid_b_ref;
logic [9:0] data_out_ref;
logic ready_a_dut;
logic valid_b_dut;
logic [9:0] data_out_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ready_a_ref),.valid_b(valid_b_ref),.data_out(data_out_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ready_a_dut),.valid_b(valid_b_dut),.data_out(data_out_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; if(ready_a_ref !== 1'bx && ready_a_ref !== ready_a_dut) bad=1;
if(valid_b_ref !== 1'bx && valid_b_ref !== valid_b_dut) bad=1;
for(int k=0;k<10;k=k+1) if(data_out_ref[k] !== 1'bx && data_out_ref[k] !== data_out_dut[k]) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst_n=0;
data_in=0; valid_a=0; ready_b=0;
for(integer i=0;i<500;i=i+1) begin
  @(negedge clk);
  data_in=$urandom;
valid_a=$urandom;
ready_b=$urandom;
  rst_n=(i<2 || (i>=250 && i<252)) ? 0 : 1;
  
if(i>=3 && i<55) begin valid_a=1;ready_b=1;end if(i>=55 && i<75) begin valid_a=1;ready_b=0;end
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
