`timescale 1ns/1ps
module tb;
reg rst_n;
wire [5:0] second_ref,second_dut;
wire [5:0] minute_ref,minute_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.rst_n(rst_n),.clk(clk),.second(second_ref),.minute(minute_ref));
TopModule dut(.rst_n(rst_n),.clk(clk),.second(second_dut),.minute(minute_dut));
task sample;begin #1;samples=samples+1;if({second_ref,minute_ref} !== {second_dut,minute_dut}) errors=errors+1;end endtask
task tick;begin @(posedge clk);sample;end endtask
initial begin
  rst_n=0;
  #2 sample;
  repeat(2) tick;
  @(negedge clk); rst_n=1;
  for(i=0;i<3800;i=i+1) begin rst_n=1; tick; @(negedge clk); end
  rst_n=0; #1 sample;
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
