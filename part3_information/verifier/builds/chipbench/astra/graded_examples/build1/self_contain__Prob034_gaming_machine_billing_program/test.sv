`timescale 1ns/1ps
module tb;
reg clk=0;
reg rst_n=0;
reg [9:0] money=0;
reg set=0;
reg boost=0;
wire [9:0] remain_ref, remain_dut;
wire yellow_ref, yellow_dut;
wire red_ref, red_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
TopModule  candidate (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));

task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((remain_ref !== remain_dut) || (yellow_ref !== yellow_dut) || (red_ref !== red_dut)) begin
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
for(i=0;i<22;i=i+1) begin set=1;money=i;boost=i%2;tick;set=0;repeat(25) tick;end
repeat(1600) begin set=random_word()%9==0;money=random_word();boost=random_word();tick;end
reset_again;set=0;repeat(20) tick;
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

