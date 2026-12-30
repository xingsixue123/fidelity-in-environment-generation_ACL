`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg clk=0;
reg rst_n=0;
reg read_en=0;
reg write_en=0;
reg [7:0] read_addr=0;
reg [7:0] write_addr=0;
reg [3:0] write_data=0;
wire [3:0] read_data_r,read_data_d;
RefModule ref_inst(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data_r));
TopModule dut_inst(.clk(clk),.rst_n(rst_n),.read_en(read_en),.write_en(write_en),.read_addr(read_addr),.write_addr(write_addr),.write_data(write_data),.read_data(read_data_d));
always #5 clk=~clk;
task check; begin samples=samples+1; if((read_data_r !== read_data_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "self_contain__Prob030_simple_implementation_RAM",$time);end end endtask
initial rst_n=0;
integer k; initial begin
#2; check; #18;
rst_n=1;
read_en=0;
write_en=0;
read_addr=0;
write_addr=0;
write_data=0;
for(k=0;k<400;k=k+1) begin @(negedge clk); #1;
read_en=(k%7!=0);
write_en=(k%7!=0);
read_addr=($random & 7);
write_addr=($random & 7);
write_data=$random;
if(k%137==136) rst_n=0; else rst_n=1;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
