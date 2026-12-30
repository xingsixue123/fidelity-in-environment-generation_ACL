`timescale 1ns/1ps
module tb;
logic clk;
logic rst_n;
logic [7:0] A;
logic [7:0] B;
logic vld_in;
logic [15:0] lcm_out_ref;
logic [7:0] mcd_out_ref;
logic vld_out_ref;
logic [15:0] lcm_out_dut;
logic [7:0] mcd_out_dut;
logic vld_out_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_out_ref),.mcd_out(mcd_out_ref),.vld_out(vld_out_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_out_dut),.mcd_out(mcd_out_dut),.vld_out(vld_out_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; if(vld_out_ref !== 1'bx && vld_out_ref !== vld_out_dut) bad=1;
if(vld_out_ref===1) begin for(int k=0;k<16;k=k+1) if(lcm_out_ref[k] !== 1'bx && lcm_out_ref[k] !== lcm_out_dut[k]) bad=1;
for(int k=0;k<8;k=k+1) if(mcd_out_ref[k] !== 1'bx && mcd_out_ref[k] !== mcd_out_dut[k]) bad=1;
 end samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst_n=0;
A=0; B=0; vld_in=0;
for(integer i=0;i<650;i=i+1) begin
  @(negedge clk);
  A=$urandom;
B=$urandom;
vld_in=$urandom;
  rst_n=(i<2 || (i>=325 && i<327)) ? 0 : 1;
  if(i==4) begin A=8'd255; B=8'd1; vld_in=1; end else if(i>4 && i<290) begin vld_in=(i%19==0); end
A=A==0?1:A; B=B==0?1:B; vld_in=0; if(i==3) begin A=12;B=18;vld_in=1;end if(i==20) begin A=255;B=1;vld_in=1;end if(i>20 && i<270 && i%19==0) begin A=0;B=7;vld_in=1;end
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
