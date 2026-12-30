`timescale 1ns/1ps
module tb;
reg rst_n,mode;
wire [3:0] number_ref,number_dut;
wire zero_ref,zero_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.rst_n(rst_n),.mode(mode),.clk(clk),.number(number_ref),.zero(zero_ref));
TopModule dut(.rst_n(rst_n),.mode(mode),.clk(clk),.number(number_dut),.zero(zero_dut));
task sample;begin #1;samples=samples+1;if({number_ref,zero_ref} !== {number_dut,zero_dut}) errors=errors+1;end endtask
task tick;begin @(posedge clk);sample;end endtask
initial begin
  rst_n=0;
  #2 sample;
  repeat(2) tick;
  @(negedge clk); rst_n=1;
  for(i=0;i<1000;i=i+1) begin rst_n=1;mode=$urandom; tick; @(negedge clk); end
  rst_n=0; #1 sample;
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
