`timescale 1ns/1ps
module tb;
logic clk;
logic rst_n;
logic mode;
logic [3:0] number_ref;
logic zero_ref;
logic [3:0] number_dut;
logic zero_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.mode(mode),.number(number_ref),.zero(zero_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.mode(mode),.number(number_dut),.zero(zero_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; for(int k=0;k<4;k=k+1) if(number_ref[k] !== 1'bx && number_ref[k] !== number_dut[k]) bad=1;
if(zero_ref !== 1'bx && zero_ref !== zero_dut) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst_n=0;
mode=0;
for(integer i=0;i<220;i=i+1) begin
  @(negedge clk);
  mode=$urandom;
  rst_n=(i<2 || (i>=110 && i<112)) ? 0 : 1;
  
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
