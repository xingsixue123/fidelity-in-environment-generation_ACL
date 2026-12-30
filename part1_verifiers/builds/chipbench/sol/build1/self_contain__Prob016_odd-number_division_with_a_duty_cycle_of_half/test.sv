`timescale 1ns/1ps
module tb;
reg clk_in=0; initial forever #5 clk_in=~clk_in;
reg  rst;
wire  clk_out7_ref, clk_out7_dut;
RefModule ref_inst(.clk_in(clk_in),.rst(rst),.clk_out7(clk_out7_ref));
TopModule dut_inst(.clk_in(clk_in),.rst(rst),.clk_out7(clk_out7_dut));
integer errors=0,samples=0;
always @(posedge clk_in or negedge clk_in) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({clk_out7_ref} !== {clk_out7_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{clk_out7_ref},{clk_out7_dut}); end end
end
integer step;
initial begin
 rst=0;
 #17;
 rst=1;
 for(step=0;step<300;step=step+1) begin
 @(negedge clk_in);
 rst=1;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
