`timescale 1ns/1ps
module tb;
reg clk=0; initial forever #5 clk=~clk;
reg  rst;
reg  d1;
reg  d2;
reg  sel;
wire  out1_ref, out1_dut;
wire  out2_ref, out2_dut;
wire  out3_ref, out3_dut;
RefModule ref_inst(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_ref),.out2(out2_ref),.out3(out3_ref));
TopModule dut_inst(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_dut),.out2(out2_dut),.out3(out3_dut));
integer errors=0,samples=0;
always @(posedge clk or negedge clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({out1_ref,out2_ref,out3_ref} !== {out1_dut,out2_dut,out3_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{out1_ref,out2_ref,out3_ref},{out1_dut,out2_dut,out3_dut}); end end
end
integer step;
initial begin
 rst=0;
 d1=0;
 d2=0;
 sel=0;
 #17;
 rst=1;
 for(step=0;step<1200;step=step+1) begin
 @(negedge clk);
 rst=($urandom_range(0,149)==0)?0:1;
 d1=$urandom;
 d2=$urandom;
 sel=$urandom;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
