`timescale 1ns/1ps
module tb;
logic clk;
logic rst_n;
logic pass_request;
logic [7:0] clock_ref;
logic red_ref;
logic yellow_ref;
logic green_ref;
logic [7:0] clock_dut;
logic red_dut;
logic yellow_dut;
logic green_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_ref),.red(red_ref),.yellow(yellow_ref),.green(green_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_dut),.red(red_dut),.yellow(yellow_dut),.green(green_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; for(int k=0;k<8;k=k+1) if(clock_ref[k] !== 1'bx && clock_ref[k] !== clock_dut[k]) bad=1;
if(red_ref !== 1'bx && red_ref !== red_dut) bad=1;
if(yellow_ref !== 1'bx && yellow_ref !== yellow_dut) bad=1;
if(green_ref !== 1'bx && green_ref !== green_dut) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst_n=0;
pass_request=0;
for(integer i=0;i<300;i=i+1) begin
  @(negedge clk);
  pass_request=$urandom;
  rst_n=(i<2 || (i>=150 && i<152)) ? 0 : 1;
  
if(i<120) pass_request=0; else if(i<180) pass_request=1;
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
