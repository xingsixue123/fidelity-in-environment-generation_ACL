`timescale 1ns/1ps
module tb;
reg rst;
wire clk_out_ref,clk_out_dut;
reg clk_in=0; always #5 clk_in=~clk_in;
integer errors=0,samples=0,i;
RefModule ref_i(.rst(rst),.clk_in(clk_in),.clk_out(clk_out_ref));
TopModule dut(.rst(rst),.clk_in(clk_in),.clk_out(clk_out_dut));
task sample;begin #1;samples=samples+1;if({clk_out_ref} !== {clk_out_dut}) errors=errors+1;end endtask
initial begin
  rst=0;#2 sample;repeat(2) @(posedge clk_in);#1 sample;
  @(negedge clk_in);rst=1;
  repeat(1000) begin @(clk_in);sample;end
  rst=0;#1 sample;$finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
