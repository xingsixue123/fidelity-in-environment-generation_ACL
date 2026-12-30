`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst_n;
reg read_en;
reg write_en;
reg [7:0] read_addr;
reg [7:0] write_addr;
reg [3:0] write_data;
wire [3:0] read_data_ref, read_data_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data_dut));
task check; begin samples=samples+1;
for(j=0;j<4;j=j+1) if(read_data_ref[j]!==1'bx && read_data_ref[j]!==read_data_dut[j]) errors=errors+1;
end endtask
initial begin
rst_n=0;
read_en=0;
write_en=0;
read_addr=0;
write_addr=0;
write_data=0;
#1; check; repeat(3) @(negedge clk);
rst_n=1;
for(i=0;i<1000;i=i+1) begin
@(negedge clk);
read_en=(i<8?1:i>=500 && i<508?0:($urandom%2));
write_en=(i<8?0:i>=500 && i<508?1:($urandom%2));
write_addr=i>=500 && i<508?i-500:($urandom%8);
read_addr=i<8?i:i%50==0?write_addr:($urandom%8);
write_data=$urandom;
#1; check; @(posedge clk); #1; check;
if(i==499) begin
rst_n=0;
#1;check;
rst_n=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
