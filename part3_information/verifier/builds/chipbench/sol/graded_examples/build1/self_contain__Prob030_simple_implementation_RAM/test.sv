`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg clk;
reg rst_n;
reg read_en;
reg write_en;
reg [7:0] read_addr;
reg [7:0] write_addr;
reg [3:0] write_data;
wire [3:0] read_data_ref, read_data_dut;
initial clk=0;
always #5 clk=~clk;
RefModule u_ref (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_ref));
TopModule u_dut (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_dut));
task check; begin
samples=samples+1;
if ((read_data_dut !== read_data_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
rst_n = 1'b1;
read_en=0;
write_en=0;
read_addr=0;
write_addr=0;
write_data=0;
#2;
rst_n = 1'b0;
repeat (4) @(negedge clk);
#1; check();
rst_n = 1'b1;
for(i=0;i<260;i=i+1) begin
@(negedge clk);
read_en=(i%13==0 || i%17==0 || ($urandom%4==0));
write_en=(i%13==0 || i%17==0 || ($urandom%4==0));
read_addr=(i/3)%8;
write_addr=(i/3)%8;
write_data=$urandom;
#1; check();
@(posedge clk);
#2; check();
if (i==130) begin
rst_n = 1'b0;
#1; check();
@(posedge clk); #2; check();
rst_n = 1'b1;
end
end
#10; $finish;
end
endmodule
