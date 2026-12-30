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
reg set=0;
reg [4-1:0] set_num=0;
wire zero_ref, zero_dut;
wire [4-1:0] number_ref, number_dut;
RefModule  reference(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero_ref),.number(number_ref));
TopModule  dut(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero_dut),.number(number_dut));

task check; reg bad; begin bad=0; samples=samples+1;
if((1) && ((^(zero_ref) === 1'bx) || (zero_dut !== zero_ref))) begin bad=1; if(errors<8) $display("t=%0t zero: got=%h expected=%h",$time,zero_dut,zero_ref); end
if((1) && ((^(number_ref) === 1'bx) || (number_dut !== number_ref))) begin bad=1; if(errors<8) $display("t=%0t number: got=%h expected=%h",$time,number_dut,number_ref); end
if(bad) errors=errors+1; end endtask
task tick; begin #2; check; clk=1; #1; check; #2; clk=0; #1; check; end endtask
task reset_dut; begin rst_n=0; #1; check; tick; rst_n=1; #1; check; end endtask
task pulse_reset; begin rst_n=0; #1; check; rst_n=1; #1; check; end endtask
initial begin
rst_n=1; #1;  reset_dut;
repeat(64) tick;
for(i=0;i<16;i=i+1) begin set=1; set_num=i; tick; set=0; repeat(18) tick; end
repeat(1200) begin set=rnd()%3==0; set_num=rnd(); tick; end
reset_dut; set=0; repeat(20) tick;

#2; $finish; end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
