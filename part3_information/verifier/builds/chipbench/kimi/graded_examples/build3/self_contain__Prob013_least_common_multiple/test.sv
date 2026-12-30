`timescale 1ns/1ps
module tb;
reg rst_n,vld_in; reg [7:0] A,B;
wire [15:0] lcm_out_ref,lcm_out_dut;
wire [7:0] mcd_out_ref,mcd_out_dut;
wire vld_out_ref,vld_out_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.rst_n(rst_n),.vld_in(vld_in),.A(A),.B(B),.clk(clk),.lcm_out(lcm_out_ref),.mcd_out(mcd_out_ref),.vld_out(vld_out_ref));
TopModule dut(.rst_n(rst_n),.vld_in(vld_in),.A(A),.B(B),.clk(clk),.lcm_out(lcm_out_dut),.mcd_out(mcd_out_dut),.vld_out(vld_out_dut));
task sample;begin #1;samples=samples+1;if({lcm_out_ref,mcd_out_ref,vld_out_ref} !== {lcm_out_dut,mcd_out_dut,vld_out_dut}) errors=errors+1;end endtask
task tick;begin @(posedge clk);sample;end endtask
initial begin
  rst_n=0;
  #2 sample;
  repeat(2) tick;
  @(negedge clk); rst_n=1;
  for(i=0;i<1000;i=i+1) begin rst_n=1;vld_in=(i==0||i==4||i==10)||(i>12&&$urandom);A=(i==0)?0:(i==4)?12:(i==10)?7:$urandom;B=(i==0)?5:(i==4)?18:(i==10)?7:$urandom; tick; @(negedge clk); end
  rst_n=0; #1 sample;
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
