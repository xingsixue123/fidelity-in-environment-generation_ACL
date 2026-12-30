`timescale 1ns/1ps
module tb;
reg rst_n,valid_a,ready_b; reg [7:0] data_in;
wire ready_a_ref,ready_a_dut;
wire valid_b_ref,valid_b_dut;
wire [9:0] data_out_ref,data_out_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.rst_n(rst_n),.valid_a(valid_a),.ready_b(ready_b),.data_in(data_in),.clk(clk),.ready_a(ready_a_ref),.valid_b(valid_b_ref),.data_out(data_out_ref));
TopModule dut(.rst_n(rst_n),.valid_a(valid_a),.ready_b(ready_b),.data_in(data_in),.clk(clk),.ready_a(ready_a_dut),.valid_b(valid_b_dut),.data_out(data_out_dut));
task sample;begin #1;samples=samples+1;if({ready_a_ref,valid_b_ref,data_out_ref} !== {ready_a_dut,valid_b_dut,data_out_dut}) errors=errors+1;end endtask
task tick;begin @(posedge clk);sample;end endtask
initial begin
  rst_n=0;
  #2 sample;
  repeat(2) tick;
  @(negedge clk); rst_n=1;
  for(i=0;i<1000;i=i+1) begin rst_n=1;valid_a=$urandom;ready_b=$urandom;data_in=$urandom; tick; @(negedge clk); end
  rst_n=0; #1 sample;
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
