`timescale 1ns/1ps
module tb;
reg clk=0;
reg rst=0;
reg data=0;
wire flag_ref, flag_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
TopModule  candidate (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((flag_ref !== flag_dut)) begin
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
   rst=0; #1; check;
   repeat(3) tick;
   rst=1; #1; check;
 end
endtask

initial begin
rst=1; #1; rst=0;
clk=1; #2; clk=0; #2; checking=1; check;
repeat(2) tick;
rst=1; #2; check;
for(i=0;i<256;i=i+1) for(j=7;j>=0;j=j-1) begin data=(i>>j)&1; tick; end
reset_again;repeat(1000) begin data=random_word();tick;end
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

