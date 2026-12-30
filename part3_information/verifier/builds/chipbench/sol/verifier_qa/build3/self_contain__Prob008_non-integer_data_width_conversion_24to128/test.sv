`timescale 1ns/1ps
module tb;
logic clk;
logic rst_n;
logic valid_in;
logic [23:0] data_in;
logic valid_out_ref;
logic [127:0] data_out_ref;
logic valid_out_dut;
logic [127:0] data_out_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_ref),.data_out(data_out_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_dut),.data_out(data_out_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; if(valid_out_ref !== 1'bx && valid_out_ref !== valid_out_dut) bad=1;
for(int k=0;k<128;k=k+1) if(data_out_ref[k] !== 1'bx && data_out_ref[k] !== data_out_dut[k]) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst_n=0;
valid_in=0; data_in=0;
for(integer i=0;i<400;i=i+1) begin
  @(negedge clk);
  valid_in=$urandom;
data_in=$urandom;
  rst_n=(i<2 || (i>=200 && i<202)) ? 0 : 1;
  
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
