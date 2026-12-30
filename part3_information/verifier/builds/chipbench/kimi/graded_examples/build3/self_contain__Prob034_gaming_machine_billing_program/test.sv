`timescale 1ns/1ps
module tb;
reg rst_n,set,boost; reg [9:0] money;
wire [9:0] remain_ref,remain_dut;
wire yellow_ref,yellow_dut;
wire red_ref,red_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.rst_n(rst_n),.set(set),.boost(boost),.money(money),.clk(clk),.remain(remain_ref),.yellow(yellow_ref),.red(red_ref));
TopModule dut(.rst_n(rst_n),.set(set),.boost(boost),.money(money),.clk(clk),.remain(remain_dut),.yellow(yellow_dut),.red(red_dut));
task sample;begin #1;samples=samples+1;if({remain_ref,yellow_ref,red_ref} !== {remain_dut,yellow_dut,red_dut}) errors=errors+1;end endtask
task tick;begin @(posedge clk);sample;end endtask
initial begin
  rst_n=0;
  #2 sample;
  repeat(2) tick;
  @(negedge clk); rst_n=1;
  for(i=0;i<1000;i=i+1) begin rst_n=1;set=$urandom;boost=$urandom;money=$urandom; tick; @(negedge clk); end
  rst_n=0; #1 sample;
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
