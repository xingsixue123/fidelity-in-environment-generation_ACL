`timescale 1ns/1ps
module tb;
reg rst,d1,d2,sel;
wire out1_ref,out1_dut;
wire out2_ref,out2_dut;
wire out3_ref,out3_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.rst(rst),.d1(d1),.d2(d2),.sel(sel),.clk(clk),.out1(out1_ref),.out2(out2_ref),.out3(out3_ref));
TopModule dut(.rst(rst),.d1(d1),.d2(d2),.sel(sel),.clk(clk),.out1(out1_dut),.out2(out2_dut),.out3(out3_dut));
task sample;begin #1;samples=samples+1;if({out1_ref,out2_ref,out3_ref} !== {out1_dut,out2_dut,out3_dut}) errors=errors+1;end endtask
task tick;begin @(posedge clk);sample;end endtask
initial begin
  rst=0;
  #2 sample;
  repeat(2) tick;
  @(negedge clk); rst=1;
  for(i=0;i<1000;i=i+1) begin rst=1;d1=$urandom;d2=$urandom;sel=$urandom; tick; @(negedge clk); end
  rst=0; #1 sample;
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
