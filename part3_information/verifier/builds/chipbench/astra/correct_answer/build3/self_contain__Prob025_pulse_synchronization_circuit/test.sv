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
reg clk_fast=0;
reg clk_slow=0;
reg rst_n=0;
reg data_in=0;
wire data_out_ref, data_out_dut;
RefModule  reference(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out_ref));
TopModule  dut(.clk_fast(clk_fast),.clk_slow(clk_slow),.rst_n(rst_n),.data_in(data_in),.data_out(data_out_dut));
task check; reg bad; begin bad=0; samples=samples+1;
if((1) && ((^(data_out_ref) === 1'bx) || (data_out_dut !== data_out_ref))) begin bad=1; if(errors<8) $display("t=%0t data_out: got=%h expected=%h",$time,data_out_dut,data_out_ref); end
if(bad) errors=errors+1; end endtask

always #5 clk_fast=~clk_fast;
initial begin #3; forever #50 clk_slow=~clk_slow; end
reg checking=0;
always @(clk_fast or clk_slow) begin #1; if(checking) check; end
initial begin
 rst_n=1; #1; rst_n=0; #1; checking=1; check;
 #125; rst_n=1;
 for(i=0;i<160;i=i+1) begin
  repeat(45+(i%10)) @(negedge clk_fast);
  data_in=1; @(negedge clk_fast); data_in=0;
 end
 // Reset while a pulse is in flight, without either active clock edge.
 repeat(50) @(negedge clk_fast); data_in=1; @(negedge clk_fast); data_in=0;
 #2; rst_n=0; #1; check; #107; rst_n=1;
 repeat(100) @(negedge clk_fast);
 for(i=0;i<20;i=i+1) begin
 data_in=1; @(negedge clk_fast); data_in=0; repeat(49) @(negedge clk_fast);
 end
 #400; $finish;
end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
