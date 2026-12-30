`timescale 1ns/1ps
module tb;
reg clk=0; initial forever #5 clk=~clk;
reg  rst_n;
wire [5:0] second_ref, second_dut;
wire [5:0] minute_ref, minute_dut;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.second(second_ref),.minute(minute_ref));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.second(second_dut),.minute(minute_dut));
integer errors=0,samples=0;
always @(posedge clk or negedge clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({second_ref,minute_ref} !== {second_dut,minute_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{second_ref,minute_ref},{second_dut,minute_dut}); end end
end
integer step;
initial begin
 rst_n=0;
 #17;
 rst_n=1;
 for(step=0;step<4500;step=step+1) begin
 @(negedge clk);
 rst_n=1;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
