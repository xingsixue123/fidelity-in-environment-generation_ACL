`timescale 1ns/1ps
module tb;
reg clk=0;
reg rst=0;
reg d1=0;
reg d2=0;
reg sel=0;
wire out1_ref, out1_dut;
wire out2_ref, out2_dut;
wire out3_ref, out3_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
TopModule  candidate (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));

task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((out1_ref !== out1_dut) || (out2_ref !== out2_dut) || (out3_ref !== out3_dut)) begin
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
for(i=0;i<2;i=i+1) begin sel=i;d1=1;d2=0;repeat(25) tick;d1=0;d2=1;repeat(25) tick;d1=1;repeat(25) tick;end
repeat(1000) begin sel=random_word();d1=random_word();d2=random_word();tick;end
reset_again;repeat(10) tick;
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

