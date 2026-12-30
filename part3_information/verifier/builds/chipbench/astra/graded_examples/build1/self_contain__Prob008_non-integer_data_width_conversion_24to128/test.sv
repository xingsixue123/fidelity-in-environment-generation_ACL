`timescale 1ns/1ps
module tb;
reg clk=0;
reg rst_n=0;
reg valid_in=0;
reg [23:0] data_in=0;
wire valid_out_ref, valid_out_dut;
wire [127:0] data_out_ref, data_out_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_ref), .data_out(data_out_ref));
TopModule  candidate (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_dut), .data_out(data_out_dut));

task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((valid_out_ref !== valid_out_dut) || (data_out_ref !== data_out_dut)) begin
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
valid_in=1;
for(i=0;i<260;i=i+1) begin data_in=random_word();tick;end
valid_in=0;repeat(20) begin data_in=random_word();tick;end
repeat(1500) begin valid_in=random_word()%3!=0;data_in=random_word();tick;end
for(k=0;k<18;k=k+1) begin reset_again;valid_in=1;repeat(k) begin data_in=random_word();tick;end valid_in=0;repeat(3) tick;end
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

