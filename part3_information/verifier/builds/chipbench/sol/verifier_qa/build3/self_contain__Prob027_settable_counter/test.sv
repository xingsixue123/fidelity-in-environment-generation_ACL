`timescale 1ns/1ps
module tb;
logic clk;
logic rst_n;
logic set;
logic [3:0] set_num;
logic zero_ref;
logic [3:0] number_ref;
logic zero_dut;
logic [3:0] number_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero_ref),.number(number_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero_dut),.number(number_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; if(zero_ref !== 1'bx && zero_ref !== zero_dut) bad=1;
for(int k=0;k<4;k=k+1) if(number_ref[k] !== 1'bx && number_ref[k] !== number_dut[k]) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst_n=0;
set=0; set_num=0;
for(integer i=0;i<250;i=i+1) begin
  @(negedge clk);
  set=$urandom;
set_num=$urandom;
  rst_n=(i<2 || (i>=125 && i<127)) ? 0 : 1;
  
if(i<25) set=0; if(i==30) begin set=1;set_num=15;end if(i==31) set=0;
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
