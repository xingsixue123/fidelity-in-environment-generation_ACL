`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg inputReady=0;
reg reset_n=0;
reg clk=0;
wire readM_ref, readM_dut;
wire [15:0] address_ref, address_dut;
wire [15:0] num_inst_ref, num_inst_dut;
wire [15:0] output_port_ref, output_port_dut;
tri [15:0] data_ref, data_dut;
reg [15:0] bus_value=0;
assign data_ref = (readM_ref && inputReady) ? bus_value : 16'bz;
assign data_dut = (readM_dut && inputReady) ? bus_value : 16'bz;
initial forever #5 clk=~clk;
RefModule good(.readM(readM_ref), .address(address_ref), .data(data_ref), .inputReady(inputReady), .reset_n(reset_n), .clk(clk), .num_inst(num_inst_ref), .output_port(output_port_ref));
TopModule dut(.readM(readM_dut), .address(address_dut), .data(data_dut), .inputReady(inputReady), .reset_n(reset_n), .clk(clk), .num_inst(num_inst_dut), .output_port(output_port_dut));
task check; begin
samples=samples+1;
if (readM_ref !== 1'bx && readM_dut !== readM_ref) errors=errors+1;
for(integer bitidx=0; bitidx<16; bitidx=bitidx+1) if (address_ref[bitidx] !== 1'bx && address_dut[bitidx] !== address_ref[bitidx]) errors=errors+1;
for(integer bitidx=0; bitidx<16; bitidx=bitidx+1) if (num_inst_ref[bitidx] !== 1'bx && num_inst_dut[bitidx] !== num_inst_ref[bitidx]) errors=errors+1;
for(integer bitidx=0; bitidx<16; bitidx=bitidx+1) if (output_port_ref[bitidx] !== 1'bx && output_port_dut[bitidx] !== output_port_ref[bitidx]) errors=errors+1;
for(integer bitidx=0; bitidx<16; bitidx=bitidx+1) if (data_ref[bitidx] !== 1'bx && data_dut[bitidx] !== data_ref[bitidx]) errors=errors+1;
end endtask
always @(posedge clk) begin #1; check(); end
always @(negedge clk) begin #1; check(); end
initial begin
reset_n=0;
repeat(3) @(negedge clk);
reset_n=1;
inputReady=1;
for(step=0;step<180;step=step+1) begin @(negedge clk); bus_value=16'hf000; end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
