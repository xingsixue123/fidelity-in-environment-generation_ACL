`timescale 1ns/1ps
module tb;
reg rst_n,pass_request;
wire [7:0] clock_ref,clock_dut;
wire red_ref,red_dut;
wire yellow_ref,yellow_dut;
wire green_ref,green_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.rst_n(rst_n),.pass_request(pass_request),.clk(clk),.clock(clock_ref),.red(red_ref),.yellow(yellow_ref),.green(green_ref));
TopModule dut(.rst_n(rst_n),.pass_request(pass_request),.clk(clk),.clock(clock_dut),.red(red_dut),.yellow(yellow_dut),.green(green_dut));
task sample;begin #1;samples=samples+1;if({clock_ref,red_ref,yellow_ref,green_ref} !== {clock_dut,red_dut,yellow_dut,green_dut}) errors=errors+1;end endtask
task tick;begin @(posedge clk);sample;end endtask
initial begin
  rst_n=0;
  #2 sample;
  repeat(2) tick;
  @(negedge clk); rst_n=1;
  for(i=0;i<500;i=i+1) begin rst_n=1;pass_request=($urandom%16==0); tick; @(negedge clk); end
  rst_n=0; #1 sample;
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
