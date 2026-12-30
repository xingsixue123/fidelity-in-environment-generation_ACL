`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst_n = '0;
reg valid_in = '0;
reg [23:0] data_in = '0;
wire valid_out_ref, valid_out_dut;
wire [127:0] data_out_ref, data_out_dut;
integer errors=0, samples=0;
integer i,j,k,t;
reg checking=0;
reg [31:0] random_state=32'h7139ac4d;
function [31:0] rnd;
 begin
 random_state=random_state^(random_state<<13);
 random_state=random_state^(random_state>>17);
 random_state=random_state^(random_state<<5);
 rnd=random_state;
 end
endfunction
RefModule  ref_model (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_ref), .data_out(data_out_ref));
TopModule  dut (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_dut), .data_out(data_out_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if (valid_out_dut !== valid_out_ref) bad=1;
if (data_out_dut !== data_out_ref) bad=1;
 samples=samples+1;
 if(bad) begin
 errors=errors+1;
 if(errors<=8) $display("Mismatch at %0t", $time);
 end
 end
 end
endtask
task tick;
 begin
 #4; check; clk=1; #1; check;
 #4; clk=0; #1; check;
 end
endtask

task reset_dut;
 begin
 rst_n=1; #1; rst_n=0; #1; checking=1; check;
 tick; tick; rst_n=1;
 end
endtask


initial begin
 
 reset_dut;
 valid_in=1;for(i=0;i<128;i=i+1) begin data_in={i[7:0],8'h96,~i[7:0]};tick;end
repeat(1200) begin data_in=rnd();valid_in=rnd()%3!=0;tick;end
for(i=0;i<17;i=i+1) begin reset_dut;valid_in=1;repeat(i) begin data_in=rnd();tick;end reset_dut;valid_in=0;repeat(3) tick;end
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
