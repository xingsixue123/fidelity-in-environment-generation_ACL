`timescale 1ns/1ps
module tb;
reg clk=0; initial forever #5 clk=~clk;
reg  rst_n;
reg  valid_in;
reg [23:0] data_in;
wire  valid_out_ref, valid_out_dut;
wire [127:0] data_out_ref, data_out_dut;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_ref),.data_out(data_out_ref));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_dut),.data_out(data_out_dut));
integer errors=0,samples=0;
always @(posedge clk or negedge clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({valid_out_ref,data_out_ref} !== {valid_out_dut,data_out_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{valid_out_ref,data_out_ref},{valid_out_dut,data_out_dut}); end end
end
integer step;
initial begin
 rst_n=0;
 valid_in=0;
 data_in=0;
 #17;
 rst_n=1;
 for(step=0;step<500;step=step+1) begin
 @(negedge clk);
 rst_n=($urandom_range(0,149)==0)?0:1;
 valid_in=$urandom;
 data_in=$urandom;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
