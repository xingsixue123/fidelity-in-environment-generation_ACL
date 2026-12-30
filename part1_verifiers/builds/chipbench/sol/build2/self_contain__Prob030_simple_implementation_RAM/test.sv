`timescale 1ns/1ps
module tb;
reg clk=0; always #5 clk=~clk;
reg rst_n=0;
reg read_en=0;
reg write_en=0;
reg [7:0] read_addr=0;
reg [7:0] write_addr=0;
reg [3:0] write_data=0;
wire [3:0] read_data_r,read_data_c;
integer errors=0,samples=0;
RefModule r(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data_r));
TopModule dut(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data_c));
task check;begin samples=samples+1;if((read_data_r !== read_data_c)) errors=errors+1;end endtask
always @(posedge clk) begin #1; if(testing) check();end
always @(negedge clk) begin #1; if(testing) check();end
reg testing=0;integer i;
initial begin
repeat(3) @(negedge clk);
rst_n=1;
testing=1;
for(i=0;i<500;i=i+1) begin
@(negedge clk);
read_en=$urandom;
write_en=$urandom;
read_addr=$urandom;
write_addr=$urandom;
write_data=$urandom;
read_addr=i%8;write_addr=(i/3)%8;write_en=(i%3)==0;read_en=1;
if(i==250) begin rst_n=0;#1;check();#1;rst_n=1; end
end
repeat(3) @(negedge clk);
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
