`timescale 1ns/1ps
module tb;
logic clk_in;
logic rst;
logic clk_out_ref;
logic clk_out_dut;
initial clk_in=0; always #5 clk_in=~clk_in;
RefModule good(.clk_in(clk_in),.rst(rst),.clk_out(clk_out_ref));
TopModule dut(.clk_in(clk_in),.rst(rst),.clk_out(clk_out_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; if(clk_out_ref !== 1'bx && clk_out_ref !== clk_out_dut) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk_in or negedge clk_in) begin #1; sample(); end
initial begin
rst=0;

for(integer i=0;i<1100;i=i+1) begin
  @(negedge clk_in);
  
  rst=(i<2 || (i>=550 && i<552)) ? 0 : 1;
  
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
