`timescale 1ns/1ps
module tb;
reg clk=0;
reg rst_n=0;
reg mode=0;
wire [3:0] number_ref, number_dut;
wire zero_ref, zero_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_ref), .zero(zero_ref));
TopModule  candidate (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_dut), .zero(zero_dut));

task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((number_ref !== number_dut) || (zero_ref !== zero_dut)) begin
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
mode=1;repeat(100) tick;mode=0;repeat(100) tick;
repeat(600) begin mode=random_word();tick;end
reset_again;repeat(40) tick;
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

