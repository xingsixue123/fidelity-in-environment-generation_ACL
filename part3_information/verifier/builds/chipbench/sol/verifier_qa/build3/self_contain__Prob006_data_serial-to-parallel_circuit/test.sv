`timescale 1ns/1ps
module tb;
logic clk;
logic rst_n;
logic valid_a;
logic data_a;
logic ready_a_ref;
logic valid_b_ref;
logic [5:0] data_b_ref;
logic ready_a_dut;
logic valid_b_dut;
logic [5:0] data_b_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ready_a_ref),.valid_b(valid_b_ref),.data_b(data_b_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.ready_a(ready_a_dut),.valid_b(valid_b_dut),.data_b(data_b_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; if(ready_a_ref !== 1'bx && ready_a_ref !== ready_a_dut) bad=1;
if(valid_b_ref !== 1'bx && valid_b_ref !== valid_b_dut) bad=1;
for(int k=0;k<6;k=k+1) if(data_b_ref[k] !== 1'bx && data_b_ref[k] !== data_b_dut[k]) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst_n=0;
valid_a=0; data_a=0;
for(integer i=0;i<400;i=i+1) begin
  @(negedge clk);
  valid_a=$urandom;
data_a=$urandom;
  rst_n=(i<2 || (i>=200 && i<202)) ? 0 : 1;
  
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
