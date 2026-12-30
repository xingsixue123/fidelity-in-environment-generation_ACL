`timescale 1ns/1ps
module tb;
reg clk=0;
reg rst_n=0;
reg data=0;
wire match_ref, match_dut;
wire not_match_ref, not_match_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(not_match_ref));
TopModule  candidate (.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(not_match_dut));

task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((match_ref !== match_dut) || (not_match_ref !== not_match_dut)) begin
       if(errors<5) $display("Mismatch at %0t", $time);
       errors=errors+1;
     end
   end
 end
endtask
task tick;
 begin
   #2; check;
   clk=1; #2; check;
   clk=0; #2; check;
 end
endtask
task reset_again;
 begin
   rst_n=0; #1; check;
   repeat(3) tick;
   rst_n=1; #1; check;
 end
endtask

initial begin
rst_n=1; #1; rst_n=0;
clk=1; #2; clk=0; #2; checking=1; check;
repeat(2) tick;
rst_n=1; #2; check;
for(i=0;i<64;i=i+1) for(j=5;j>=0;j=j-1) begin data=(i>>j)&1; tick; end
repeat(250) begin data=random_word();tick;end
reset_again;
for(i=0;i<64;i=i+1) for(j=5;j>=0;j=j-1) begin data=(i>>j)&1; tick; end
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

