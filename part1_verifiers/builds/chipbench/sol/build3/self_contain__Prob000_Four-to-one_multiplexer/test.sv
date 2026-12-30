`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg [1:0] d0=0;
reg [1:0] d1=0;
reg [1:0] d2=0;
reg [1:0] d3=0;
reg [1:0] sel=0;
wire [1:0] mux_out_r,mux_out_d;
RefModule ref_inst(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_r));
TopModule dut_inst(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_d));
task check; begin samples=samples+1; if((mux_out_r !== mux_out_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob000_Four-to-one_multiplexer",$time);end end endtask
integer k; initial begin
d0=0;
d1=0;
d2=0;
d3=0;
sel=0;
for(k=0;k<300;k=k+1) begin #5;
d0=$random;
d1=$random;
d2=$random;
d3=$random;
sel=$random;
#2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
