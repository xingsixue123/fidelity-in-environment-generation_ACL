`timescale 1ns/1ps
module tb;
reg clk_fast=0;
reg clk_slow=0;
reg rst_n=0;
reg data_in=0;
wire data_out_ref, data_out_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_ref));
TopModule  candidate (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_dut));
integer time_step=0;
task step;begin
 #1;time_step=time_step+1;
 if(time_step%2==0) clk_fast=~clk_fast;
 if(time_step%20==1) clk_slow=~clk_slow;
 #1;check;
end endtask
task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((data_out_ref !== data_out_dut)) begin
       if(errors<5) $display("Mismatch at %0t", $time);
       errors=errors+1;
     end
   end
 end
endtask

initial begin
checking=1;
rst_n=1;#1;rst_n=0;repeat(100) step;checking=1;check;rst_n=1;
for(i=0;i<65;i=i+1) begin
 data_in=0;repeat(200+(i%20)) step;
 // Assert away from clock edges; one fast sampling edge per pulse.
 while(clk_fast) step;
 data_in=1;repeat(4) step;data_in=0;
end
repeat(250) step;
rst_n=0;#1;check;repeat(120) step;rst_n=1;data_in=1;repeat(12) step;data_in=0;repeat(300) step;
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

