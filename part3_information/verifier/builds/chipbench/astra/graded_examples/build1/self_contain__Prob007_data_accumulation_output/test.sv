`timescale 1ns/1ps
module tb;
reg clk=0;
reg rst_n=0;
reg [7:0] data_in=0;
reg valid_a=0;
reg ready_b=0;
wire ready_a_ref, ready_a_dut;
wire valid_b_ref, valid_b_dut;
wire [9:0] data_out_ref, data_out_dut;
integer errors=0, samples=0;
integer i,j,k;
reg checking=0, completed=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule  oracle (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_out(data_out_ref));
TopModule  candidate (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_out(data_out_dut));

task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((ready_a_ref !== ready_a_dut) || (valid_b_ref !== valid_b_dut) || (data_out_ref !== data_out_dut)) begin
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
ready_b=1;valid_a=1;data_in=255;repeat(20) tick;
ready_b=0;repeat(20) begin data_in=random_word();tick;end
ready_b=1;repeat(30) tick;
repeat(1800) begin valid_a=random_word()%4!=0;ready_b=random_word()%3!=0;data_in=random_word();tick;end
reset_again;valid_a=1;ready_b=1;repeat(20) tick;
completed=1; $finish;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) errors=errors+1;
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule

