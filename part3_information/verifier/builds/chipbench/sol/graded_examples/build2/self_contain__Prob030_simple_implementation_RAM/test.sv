`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg clk=0;
reg rst_n=0;
reg read_en=0;
reg write_en=0;
reg [7:0] read_addr=0;
reg [7:0] write_addr=0;
reg [3:0] write_data=0;
wire [3:0] read_data_ref, read_data_dut;
initial forever #5 clk=~clk;
RefModule good(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_dut));
task check; begin
samples=samples+1;
for(integer bitidx=0; bitidx<4; bitidx=bitidx+1) if (read_data_ref[bitidx] !== 1'bx && read_data_dut[bitidx] !== read_data_ref[bitidx]) errors=errors+1;
end endtask
always @(posedge clk) begin #1; check(); end
always @(negedge clk) begin #1; check(); end
initial begin
rst_n=0;
repeat(3) @(negedge clk);
rst_n=1;
for(step=0;step<160;step=step+1) begin
@(negedge clk);
read_en=(step%5!=0); write_en=(step<16 || step%4==0); read_addr=(step/2)%8; write_addr=step%8; write_data=step[3:0];
if (step==80) begin rst_n=0; end else if(step==82) begin rst_n=1; end
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
