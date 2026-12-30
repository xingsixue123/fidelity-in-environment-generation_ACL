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
reg data=0;
reg data_valid=0;
wire match_ref, match_dut;
RefModule  reference(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(match_ref));
TopModule  dut(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(match_dut));

task check; reg bad; begin bad=0; samples=samples+1;
if((1) && ((^(match_ref) === 1'bx) || (match_dut !== match_ref))) begin bad=1; if(errors<8) $display("t=%0t match: got=%h expected=%h",$time,match_dut,match_ref); end
if(bad) errors=errors+1; end endtask
task tick; begin #2; check; clk=1; #1; check; #2; clk=0; #1; check; end endtask
task reset_dut; begin rst_n=0; #1; check; tick; rst_n=1; #1; check; end endtask
task pulse_reset; begin rst_n=0; #1; check; rst_n=1; #1; check; end endtask
initial begin
rst_n=1; #1;  reset_dut;
for(i=0;i<256;i=i+1) begin
 for(j=7;j>=0;j=j-1) begin data_valid=1; data=(i>>j)&1; tick; end
 data_valid=0; tick;
end
repeat(3000) begin data=rnd(); data_valid=(rnd()%4!=0); tick; end
reset_dut; repeat(8) tick;
reset_dut; data_valid=1; data=0; tick; data=1; tick; tick;
pulse_reset; data=0; tick; repeat(5) tick;

#2; $finish; end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
