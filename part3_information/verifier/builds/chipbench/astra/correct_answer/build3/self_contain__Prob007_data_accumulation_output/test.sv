`timescale 1ns/1ps
module tb;

integer errors=0, samples=0;
integer i,j,k;
reg [31:0] random_state=32'h91e10da5;
function [31:0] rnd;
 begin
 random_state=random_state^(random_state<<13);
 random_state=random_state^(random_state>>17);
 random_state=random_state^(random_state<<5);
 rnd=random_state;
 end
endfunction
function [31:0] edge32(input integer n);
 begin case(n)
 0:edge32=0; 1:edge32=1; 2:edge32=32'hffffffff; 3:edge32=32'h80000000;
 4:edge32=32'h7fffffff; 5:edge32=32'h80000001; 6:edge32=32'hfffffffe;
 7:edge32=31; 8:edge32=32; 9:edge32=33; 10:edge32=32'haaaaaaaa; default:edge32=32'h55555555;
 endcase end
endfunction
reg clk=0;
reg rst_n=0;
reg [8-1:0] data_in=0;
reg valid_a=0;
reg ready_b=0;
wire ready_a_ref, ready_a_dut;
wire valid_b_ref, valid_b_dut;
wire [10-1:0] data_out_ref, data_out_dut;
RefModule  reference(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ready_a_ref),.valid_b(valid_b_ref),.data_out(data_out_ref));
TopModule  dut(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ready_a_dut),.valid_b(valid_b_dut),.data_out(data_out_dut));

task check; reg bad; begin bad=0; samples=samples+1;
if((1) && ((^(ready_a_ref) === 1'bx) || (ready_a_dut !== ready_a_ref))) begin bad=1; if(errors<8) $display("t=%0t ready_a: got=%h expected=%h",$time,ready_a_dut,ready_a_ref); end
if((1) && ((^(valid_b_ref) === 1'bx) || (valid_b_dut !== valid_b_ref))) begin bad=1; if(errors<8) $display("t=%0t valid_b: got=%h expected=%h",$time,valid_b_dut,valid_b_ref); end
if((1) && ((^(data_out_ref) === 1'bx) || (data_out_dut !== data_out_ref))) begin bad=1; if(errors<8) $display("t=%0t data_out: got=%h expected=%h",$time,data_out_dut,data_out_ref); end
if(bad) errors=errors+1; end endtask
task tick; begin #2; check; clk=1; #1; check; #2; clk=0; #1; check; end endtask
task reset_dut; begin rst_n=0; #1; check; tick; rst_n=1; #1; check; end endtask
task pulse_reset; begin rst_n=0; #1; check; rst_n=1; #1; check; end endtask
initial begin
rst_n=1; #1;  reset_dut;
valid_a=1; ready_b=1; data_in=255; repeat(32) tick;
ready_b=0; repeat(20) begin data_in=rnd(); tick; end
ready_b=1; repeat(32) begin data_in=rnd(); tick; end
repeat(4000) begin data_in=rnd(); valid_a=rnd()%4!=0; ready_b=rnd()%3!=0; tick; end
reset_dut; valid_a=0; ready_b=0; repeat(8) tick;

#2; $finish; end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
