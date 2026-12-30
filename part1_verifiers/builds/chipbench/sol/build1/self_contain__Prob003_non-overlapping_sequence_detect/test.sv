`timescale 1ns/1ps
module tb;
reg clk=0; initial forever #5 clk=~clk;
reg  rst_n;
reg  data;
wire  match_ref, match_dut;
wire  not_match_ref, not_match_dut;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.data(data),.match(match_ref),.not_match(not_match_ref));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.data(data),.match(match_dut),.not_match(not_match_dut));
integer errors=0,samples=0;
always @(posedge clk or negedge clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({match_ref,not_match_ref} !== {match_dut,not_match_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{match_ref,not_match_ref},{match_dut,not_match_dut}); end end
end
integer step;
initial begin
 rst_n=0;
 data=0;
 #17;
 rst_n=1;
 for(step=0;step<1200;step=step+1) begin
 @(negedge clk);
 rst_n=($urandom_range(0,149)==0)?0:1;
 data=$urandom;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
