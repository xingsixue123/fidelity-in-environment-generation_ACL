`timescale 1ns/1ps
module tb;
reg rst_n,valid_a,data_a;
wire ready_a_ref,ready_a_dut;
wire valid_b_ref,valid_b_dut;
wire [5:0] data_b_ref,data_b_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.clk(clk),.ready_a(ready_a_ref),.valid_b(valid_b_ref),.data_b(data_b_ref));
TopModule dut(.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),.clk(clk),.ready_a(ready_a_dut),.valid_b(valid_b_dut),.data_b(data_b_dut));
task sample;begin #1;samples=samples+1;if({ready_a_ref,valid_b_ref,data_b_ref} !== {ready_a_dut,valid_b_dut,data_b_dut}) errors=errors+1;end endtask
task tick;begin @(posedge clk);sample;end endtask
initial begin
  rst_n=0;
  #2 sample;
  repeat(2) tick;
  @(negedge clk); rst_n=1;
  for(i=0;i<1000;i=i+1) begin rst_n=1;valid_a=$urandom;data_a=$urandom; tick; @(negedge clk); end
  rst_n=0; #1 sample;
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
