`timescale 1ns/1ps
module tb;
reg clk=0;
reg rst_n=0;
reg [1:0] wave_choice=0;
wire [4:0] wave_ref, wave_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
TopModule  candidate (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));

task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((wave_ref !== wave_dut)) begin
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
for(i=0;i<3;i=i+1) begin wave_choice=i;repeat(170) tick;end
for(i=0;i<80;i=i+1) begin wave_choice=random_word()%3;repeat(1+(random_word()%45)) tick;end
reset_again;wave_choice=0;repeat(50) tick;
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

