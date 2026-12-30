`timescale 1ns/1ps
module tb;
reg rst,data;
wire flag_ref,flag_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.rst(rst),.data(data),.clk(clk),.flag(flag_ref));
TopModule dut(.rst(rst),.data(data),.clk(clk),.flag(flag_dut));
task sample;begin #1;samples=samples+1;if({flag_ref} !== {flag_dut}) errors=errors+1;end endtask
task tick;begin @(posedge clk);sample;end endtask
initial begin
  rst=0;
  #2 sample;
  repeat(2) tick;
  @(negedge clk); rst=1;
  for(i=0;i<1000;i=i+1) begin rst=1;data=$urandom; tick; @(negedge clk); end
  rst=0; #1 sample;
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
