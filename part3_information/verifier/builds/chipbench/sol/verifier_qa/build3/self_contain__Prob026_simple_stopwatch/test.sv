`timescale 1ns/1ps
module tb;
logic clk;
logic rst_n;
logic [5:0] second_ref;
logic [5:0] minute_ref;
logic [5:0] second_dut;
logic [5:0] minute_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.second(second_ref),.minute(minute_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.second(second_dut),.minute(minute_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; for(int k=0;k<6;k=k+1) if(second_ref[k] !== 1'bx && second_ref[k] !== second_dut[k]) bad=1;
for(int k=0;k<6;k=k+1) if(minute_ref[k] !== 1'bx && minute_ref[k] !== minute_dut[k]) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst_n=0;

for(integer i=0;i<3800;i=i+1) begin
  @(negedge clk);
  
  rst_n=(i<2) ? 0 : 1;
  
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
