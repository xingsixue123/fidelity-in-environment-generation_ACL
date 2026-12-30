`timescale 1ns/1ps
module tb;
logic clk;
logic rst_n;
logic read_en;
logic write_en;
logic [7:0] read_addr;
logic [7:0] write_addr;
logic [3:0] write_data;
logic [3:0] read_data_ref;
logic [3:0] read_data_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; for(int k=0;k<4;k=k+1) if(read_data_ref[k] !== 1'bx && read_data_ref[k] !== read_data_dut[k]) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst_n=0;
read_en=0; write_en=0; read_addr=0; write_addr=0; write_data=0;
for(integer i=0;i<400;i=i+1) begin
  @(negedge clk);
  read_en=$urandom;
write_en=$urandom;
read_addr=$urandom;
write_addr=$urandom;
write_data=$urandom;
  rst_n=(i<2 || (i>=200 && i<202)) ? 0 : 1;
  read_addr=$urandom_range(0,7); write_addr=$urandom_range(0,7); if(i%5==0) read_addr=write_addr;
if(i>=200 && i<210) read_en=0; if(i>=202 && i<210) begin write_en=1;write_addr=i-202;end
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
