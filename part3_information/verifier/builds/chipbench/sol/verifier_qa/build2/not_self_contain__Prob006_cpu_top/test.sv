`timescale 1ns/1ps
module tb;
reg clk=0,reset_n=0,inputReady=0;
always #5 clk=~clk;
reg [15:0] rom[0:255];
wire [15:0] data;
wire readM_ref,readM_dut;
wire [15:0] address_ref,address_dut,num_inst_ref,num_inst_dut,output_port_ref,output_port_dut;
reg [15:0] mem_data;
assign data=mem_data;
RefModule good(.clk(clk),.reset_n(reset_n),.inputReady(inputReady),.data(data),.readM(readM_ref),.address(address_ref),.num_inst(num_inst_ref),.output_port(output_port_ref));
TopModule dut(.clk(clk),.reset_n(reset_n),.inputReady(inputReady),.data(data),.readM(readM_dut),.address(address_dut),.num_inst(num_inst_dut),.output_port(output_port_dut));
integer errors=0,samples=0,i,j;
task check; begin samples=samples+1;
if(readM_ref!==1'bx && readM_ref!==readM_dut) errors=errors+1;
for(j=0;j<16;j=j+1) begin
if(address_ref[j]!==1'bx && address_ref[j]!==address_dut[j]) errors=errors+1;
if(num_inst_ref[j]!==1'bx && num_inst_ref[j]!==num_inst_dut[j]) errors=errors+1;
if(output_port_ref[j]!==1'bx && output_port_ref[j]!==output_port_dut[j]) errors=errors+1;
end end endtask
initial begin
for(i=0;i<256;i=i+1) rom[i]=16'h9008;
rom[0]=16'h4105; rom[1]=16'h4203; rom[2]=16'hf6c0; rom[3]=16'hfec1; rom[4]=16'h5420; rom[5]=16'h62ab; rom[6]=16'hf2c3; rom[7]=16'hfc1c; rom[8]=16'h1502; rom[9]=16'h4063; rom[10]=16'h900a;
#1; check; repeat(3) @(negedge clk); reset_n=1;
for(i=0;i<900;i=i+1) begin @(negedge clk); inputReady=(i%5!=0); mem_data=rom[readM_ref?address_ref[7:0]:address_dut[7:0]]; #1;check; @(posedge clk);#1;check;
if(i==400) begin reset_n=0;#1;check;reset_n=1;end
end #2;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
