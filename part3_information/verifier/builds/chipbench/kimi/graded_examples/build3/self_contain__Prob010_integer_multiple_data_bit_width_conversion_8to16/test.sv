`timescale 1ns/1ps
module tb;
reg rst_n,valid_in; reg [7:0] data_in;
wire valid_out_ref,valid_out_dut;
wire [15:0] data_out_ref,data_out_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.clk(clk),.valid_out(valid_out_ref),.data_out(data_out_ref));
TopModule dut(.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.clk(clk),.valid_out(valid_out_dut),.data_out(data_out_dut));
task sample;begin #1;samples=samples+1;if({valid_out_ref,data_out_ref} !== {valid_out_dut,data_out_dut}) errors=errors+1;end endtask
task tick;begin @(posedge clk);sample;end endtask
initial begin
  rst_n=0;valid_in=0;data_in=0;#2 sample;repeat(2) tick;
  @(negedge clk);rst_n=1;
  for(i=0;i<300;i=i+1) begin valid_in=1;data_in=$urandom;tick;@(negedge clk);#1 sample;end
  for(i=0;i<200;i=i+1) begin valid_in=$urandom;data_in=$urandom;tick;@(negedge clk);#1 sample;end
  valid_in=0;tick;rst_n=0;#1 sample;$finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
