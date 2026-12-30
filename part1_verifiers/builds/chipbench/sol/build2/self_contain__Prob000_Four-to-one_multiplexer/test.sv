`timescale 1ns/1ps
module tb;
reg [1:0] d0=0;
reg [1:0] d1=0;
reg [1:0] d2=0;
reg [1:0] d3=0;
reg [1:0] sel=0;
wire [1:0] mux_out_r,mux_out_c;
integer errors=0,samples=0;
RefModule r(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_r));
TopModule dut(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_c));
task check;begin samples=samples+1;if((mux_out_r !== mux_out_c)) errors=errors+1;end endtask
reg testing=0;integer i;
initial begin
#2;
testing=1;
for(i=0;i<300;i=i+1) begin
#3;
d0=$urandom;
d1=$urandom;
d2=$urandom;
d3=$urandom;
sel=$urandom;
#1;check();
end
#2;
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
