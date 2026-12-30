`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg inputReady;
reg reset_n;
reg clk;
wire readM_ref, readM_dut;
wire [15:0] address_ref, address_dut;
wire [15:0] num_inst_ref, num_inst_dut;
wire [15:0] output_port_ref, output_port_dut;
tri [15:0] data; reg [15:0] imem[0:255];
assign data=(readM_ref||readM_dut)?imem[readM_ref?address_ref[7:0]:address_dut[7:0]]:16'hzzzz;
RefModule u_ref(.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.data(data),.readM(readM_ref),.address(address_ref),.num_inst(num_inst_ref),.output_port(output_port_ref));
TopModule u_dut(.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.data(data),.readM(readM_dut),.address(address_dut),.num_inst(num_inst_dut),.output_port(output_port_dut));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) if(readM_ref !== 1'bx && readM_ref !== readM_dut) bad=1;
if(1) for(j=0;j<16;j=j+1) if(address_ref[j] !== 1'bx && address_ref[j] !== address_dut[j]) bad=1;
if(1) for(j=0;j<16;j=j+1) if(num_inst_ref[j] !== 1'bx && num_inst_ref[j] !== num_inst_dut[j]) bad=1;
if(1) for(j=0;j<16;j=j+1) if(output_port_ref[j] !== 1'bx && output_port_ref[j] !== output_port_dut[j]) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk=1;#1;check;#4 clk=0;#1;check;end endtask
initial begin
inputReady=1;
reset_n=0;
clk=0;
for(integer k=0;k<256;k=k+1) imem[k]=16'h9000;
imem[0]=16'h4103;imem[1]=16'h4205;imem[2]=16'hf6c0;imem[3]=16'hfc1c;imem[4]=16'h1f02;imem[5]=16'h4301;imem[6]=16'h5b0f;imem[7]=16'h6302;imem[8]=16'hfb41;imem[9]=16'hf6c3;imem[10]=16'hfc1c;imem[11]=16'h900b;
step;step;
reset_n=1;
#1;check;
repeat(100) step; reset_n=0;#1;check;step;reset_n=1;repeat(100) step;
repeat(400) begin
inputReady=$urandom_range(0,3)!=0;
step;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
