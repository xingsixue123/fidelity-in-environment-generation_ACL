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
reg pass_request=0;
wire [8-1:0] clock_ref, clock_dut;
wire red_ref, red_dut;
wire yellow_ref, yellow_dut;
wire green_ref, green_dut;
RefModule  reference(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_ref),.red(red_ref),.yellow(yellow_ref),.green(green_ref));
TopModule  dut(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_dut),.red(red_dut),.yellow(yellow_dut),.green(green_dut));

task check; reg bad; begin bad=0; samples=samples+1;
if((1) && ((^(clock_ref) === 1'bx) || (clock_dut !== clock_ref))) begin bad=1; if(errors<8) $display("t=%0t clock: got=%h expected=%h",$time,clock_dut,clock_ref); end
if((1) && ((^(red_ref) === 1'bx) || (red_dut !== red_ref))) begin bad=1; if(errors<8) $display("t=%0t red: got=%h expected=%h",$time,red_dut,red_ref); end
if((1) && ((^(yellow_ref) === 1'bx) || (yellow_dut !== yellow_ref))) begin bad=1; if(errors<8) $display("t=%0t yellow: got=%h expected=%h",$time,yellow_dut,yellow_ref); end
if((1) && ((^(green_ref) === 1'bx) || (green_dut !== green_ref))) begin bad=1; if(errors<8) $display("t=%0t green: got=%h expected=%h",$time,green_dut,green_ref); end
if(bad) errors=errors+1; end endtask
task tick; begin #2; check; clk=1; #1; check; #2; clk=0; #1; check; end endtask
task reset_dut; begin rst_n=0; #1; check; tick; rst_n=1; #1; check; end endtask
task pulse_reset; begin rst_n=0; #1; check; rst_n=1; #1; check; end endtask
initial begin
rst_n=1; #1;  reset_dut;
repeat(320) tick;
for(i=0;i<2000;i=i+1) begin
 pass_request=(i%83==7)||(i%83==34)||(i%83==65); tick;
end
repeat(1800) begin pass_request=rnd()%9==0; tick; end
pass_request=1; repeat(150) tick; reset_dut; repeat(160) tick;

#2; $finish; end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
