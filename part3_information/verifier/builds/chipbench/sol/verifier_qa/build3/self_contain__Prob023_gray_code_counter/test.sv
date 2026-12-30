`timescale 1ns/1ps
module tb;
logic clk;
logic rst_n;
logic [3:0] gray_out_ref;
logic [3:0] gray_out_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.gray_out(gray_out_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.gray_out(gray_out_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; for(int k=0;k<4;k=k+1) if(gray_out_ref[k] !== 1'bx && gray_out_ref[k] !== gray_out_dut[k]) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst_n=0;

for(integer i=0;i<100;i=i+1) begin
  @(negedge clk);
  
  rst_n=(i<2 || (i>=50 && i<52)) ? 0 : 1;
  
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
