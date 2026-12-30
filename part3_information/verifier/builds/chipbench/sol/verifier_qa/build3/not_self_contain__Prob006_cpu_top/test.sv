`timescale 1ns/1ps
module tb;
reg clk=0;always #5 clk=~clk;
reg reset_n=0,inputReady=0;
wire readM_ref,readM_dut;wire [15:0] address_ref,address_dut,num_inst_ref,num_inst_dut,output_port_ref,output_port_dut;
tri [15:0] data;
reg [15:0] mem[0:31];
assign data=readM_ref ? mem[address_ref[4:0]] : readM_dut ? mem[address_dut[4:0]] : 16'hzzzz;
RefModule good(.clk(clk),.reset_n(reset_n),.inputReady(inputReady),.readM(readM_ref),.address(address_ref),.data(data),.num_inst(num_inst_ref),.output_port(output_port_ref));
TopModule dut(.clk(clk),.reset_n(reset_n),.inputReady(inputReady),.readM(readM_dut),.address(address_dut),.data(data),.num_inst(num_inst_dut),.output_port(output_port_dut));
integer errors=0,samples=0;
task sample; reg bad; begin bad=0;
if(readM_ref !== readM_dut)bad=1;
for(integer k=0;k<16;k=k+1)begin
if(address_ref[k] !== 1'bx && address_ref[k] !== address_dut[k])bad=1;
if(num_inst_ref[k] !== 1'bx && num_inst_ref[k] !== num_inst_dut[k])bad=1;
if(output_port_ref[k] !== 1'bx && output_port_ref[k] !== output_port_dut[k])bad=1;
end samples=samples+1;if(bad)errors=errors+1;end endtask
always @(posedge clk or negedge clk)begin #1;sample();end
initial begin
for(integer j=0;j<32;j=j+1)mem[j]=16'h9008;
mem[0]={4'd4,2'd0,2'd1,8'd5};
mem[1]={4'd4,2'd0,2'd2,8'd3};
mem[2]={4'd15,2'd1,2'd2,2'd3,6'd0};
mem[3]={4'd15,2'd3,2'd2,2'd0,6'd1};
mem[4]={4'd15,2'd0,2'd1,2'd0,6'd28};
mem[5]={4'd5,2'd0,2'd1,8'h55};
mem[6]={4'd6,2'd0,2'd2,8'h12};
mem[7]={4'd15,2'd1,2'd2,2'd3,6'd3};
mem[8]={4'd1,2'd0,2'd0,8'd2};
mem[9]={4'd4,2'd0,2'd0,8'd99};
mem[10]={4'd15,2'd3,2'd0,2'd0,6'd28};
mem[11]=16'h9004;
for(integer i=0;i<500;i=i+1)begin @(negedge clk);reset_n=(i>=2 && !(i>=250&&i<253));inputReady=(i%7!=0);end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
