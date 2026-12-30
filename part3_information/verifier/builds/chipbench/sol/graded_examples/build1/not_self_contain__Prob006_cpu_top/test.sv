`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg inputReady;
reg reset_n;
reg clk;
tri [15:0] data_ref, data_dut;
wire [15:0] memory_data = (address_ref==0)?16'h4105:(address_ref==1)?16'hF41C:(address_ref==2)?16'hF01D:16'hF01D;
assign data_ref = readM_ref ? memory_data : 16'bz;
assign data_dut = readM_dut ? memory_data : 16'bz;
wire readM_ref, readM_dut;
wire [15:0] address_ref, address_dut;
wire [15:0] num_inst_ref, num_inst_dut;
wire [15:0] output_port_ref, output_port_dut;
initial clk=0;
always #5 clk=~clk;
RefModule u_ref (.readM(readM_ref), .address(address_ref), .data(data_ref), .inputReady(inputReady), .reset_n(reset_n), .clk(clk), .num_inst(num_inst_ref), .output_port(output_port_ref));
TopModule u_dut (.readM(readM_dut), .address(address_dut), .data(data_dut), .inputReady(inputReady), .reset_n(reset_n), .clk(clk), .num_inst(num_inst_dut), .output_port(output_port_dut));
task check; begin
samples=samples+1;
if ((readM_dut !== readM_ref) || (address_dut !== address_ref) || (num_inst_dut !== num_inst_ref) || (output_port_dut !== output_port_ref) || (data_dut !== data_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
reset_n = 1'b1;
inputReady=0;

#2;
reset_n = 1'b0;
repeat (4) @(negedge clk);
#1; check();
reset_n = 1'b1;
for(i=0;i<260;i=i+1) begin
@(negedge clk);

inputReady=(i%20 < 16);
#1; check();
@(posedge clk);
#2; check();
if (i==130) begin
reset_n = 1'b0;
#1; check();
@(posedge clk); #2; check();
reset_n = 1'b1;
end
end
#10; $finish;
end
endmodule
