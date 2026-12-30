`timescale 1ns/1ps
module tb;
reg clk=0;
reg rst_n=0;
reg [7:0] A=0;
reg [7:0] B=0;
reg vld_in=0;
wire [15:0] lcm_out_ref, lcm_out_dut;
wire [7:0] mcd_out_ref, mcd_out_dut;
wire vld_out_ref, vld_out_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_ref), .mcd_out(mcd_out_ref), .vld_out(vld_out_ref));
TopModule  candidate (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_dut), .mcd_out(mcd_out_dut), .vld_out(vld_out_dut));

task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((lcm_out_ref !== lcm_out_dut) || (mcd_out_ref !== mcd_out_dut) || (vld_out_ref !== vld_out_dut)) begin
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
for(i=0;i<36;i=i+1) begin
 for(j=0;j<36;j=j+1) begin A=i;B=j;vld_in=1;tick;vld_in=0; k=0;
 while(!vld_out_ref && k<300) begin A=random_word();B=random_word();tick;k=k+1;end tick;
 end
end
for(i=0;i<180;i=i+1) begin A=random_word();B=random_word();vld_in=1;tick;vld_in=0;k=0;
 while(!vld_out_ref && k<300) begin A=random_word();B=random_word();vld_in=(k%7==0);tick;k=k+1;end
 vld_in=0;tick;end
A=255;B=1;vld_in=1;tick;vld_in=0;repeat(12) tick;reset_again;
A=255;B=254;vld_in=1;tick;vld_in=0;repeat(260) tick;
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

