`timescale 1ns/1ps
module tb;
reg clk=0;
reg rst_n=0;
reg [7:0] a=0;
reg [7:0] b=0;
reg [7:0] c=0;
wire [7:0] d_ref, d_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
TopModule  candidate (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));

task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((d_ref !== d_dut)) begin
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
for(i=0;i<256;i=i+1) begin a=i;b=255-i;c=128;tick;a=255;b=i;c=i;tick;end
repeat(1500) begin a=random_word();b=random_word();c=random_word();tick;end
reset_again;repeat(5) tick;
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule


module slave_mod(input clk,rst_n,input [7:0] a,b,output reg [7:0] c_out);
 always @(posedge clk or negedge rst_n) if(!rst_n) c_out<=0;else c_out<=a<b?a:b;
endmodule
