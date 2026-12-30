`timescale 1ns/1ps
module tb;
logic clk;
logic rst;
logic data;
logic flag_ref;
logic flag_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst(rst),.data(data),.flag(flag_ref));
TopModule dut(.clk(clk),.rst(rst),.data(data),.flag(flag_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; if(flag_ref !== 1'bx && flag_ref !== flag_dut) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst=0;
data=0;
for(integer i=0;i<500;i=i+1) begin
  @(negedge clk);
  data=$urandom;
  rst=(i<2 || (i>=250 && i<252)) ? 0 : 1;
  
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
