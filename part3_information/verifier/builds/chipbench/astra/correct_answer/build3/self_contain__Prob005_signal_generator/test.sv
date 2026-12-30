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
reg [2-1:0] wave_choice=0;
wire [5-1:0] wave_ref, wave_dut;
RefModule  reference(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_ref));
TopModule  dut(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_dut));

task check; reg bad; begin bad=0; samples=samples+1;
if((1) && ((^(wave_ref) === 1'bx) || (wave_dut !== wave_ref))) begin bad=1; if(errors<8) $display("t=%0t wave: got=%h expected=%h",$time,wave_dut,wave_ref); end
if(bad) errors=errors+1; end endtask
task tick; begin #2; check; clk=1; #1; check; #2; clk=0; #1; check; end endtask
task reset_dut; begin rst_n=0; #1; check; tick; rst_n=1; #1; check; end endtask
task pulse_reset; begin rst_n=0; #1; check; rst_n=1; #1; check; end endtask
initial begin
rst_n=1; #1;  reset_dut;
for(i=0;i<3;i=i+1) begin wave_choice=i; repeat(130) tick; end
for(i=0;i<250;i=i+1) begin wave_choice=rnd()%3; repeat(1+rnd()%45) tick; end
for(i=0;i<3;i=i+1) begin wave_choice=i; reset_dut; repeat(85) tick; end

#2; $finish; end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
