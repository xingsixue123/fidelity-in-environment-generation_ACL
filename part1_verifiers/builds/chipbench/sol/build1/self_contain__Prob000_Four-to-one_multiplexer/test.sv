`timescale 1ns/1ps
module tb;
reg tb_clk=0; initial forever #5 tb_clk=~tb_clk;
reg [1:0] d0;
reg [1:0] d1;
reg [1:0] d2;
reg [1:0] d3;
reg [1:0] sel;
wire [1:0] mux_out_ref, mux_out_dut;
RefModule ref_inst(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_ref));
TopModule dut_inst(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_dut));
integer errors=0,samples=0;
always @(posedge tb_clk or negedge tb_clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({mux_out_ref} !== {mux_out_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{mux_out_ref},{mux_out_dut}); end end
end
integer step;
initial begin
 d0=0;
 d1=0;
 d2=0;
 d3=0;
 sel=0;
 #17;
 for(step=0;step<1200;step=step+1) begin
 @(negedge tb_clk);
 d0=$urandom;
 d1=$urandom;
 d2=$urandom;
 d3=$urandom;
 sel=$urandom;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
