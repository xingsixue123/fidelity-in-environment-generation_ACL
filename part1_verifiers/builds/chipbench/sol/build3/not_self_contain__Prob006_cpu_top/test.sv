`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg inputReady=0;
reg reset_n=0;
reg clk=0;
wire readM_r,readM_d;
wire [15:0] address_r,address_d;
wire [15:0] num_inst_r,num_inst_d;
wire [15:0] output_port_r,output_port_d;
wire [15:0] data_r,data_d; reg [15:0] data_drive; reg data_en=0; assign data_r=data_en?data_drive:16'hzzzz; assign data_d=data_en?data_drive:16'hzzzz;
RefModule ref_inst(.readM(readM_r),.address(address_r),.data(data_r),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(num_inst_r),.output_port(output_port_r));
TopModule dut_inst(.readM(readM_d),.address(address_d),.data(data_d),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(num_inst_d),.output_port(output_port_d));
always #5 clk=~clk;
reg [15:0] mem_word=0;
always @* begin data_en=readM_r; case(address_r)
0:data_drive=16'h4105;
1:data_drive=16'h4203;
2:data_drive=16'hf6c0;
3:data_drive=16'hfc1c;
4:data_drive=16'h8308;
5:data_drive=16'h7108;
6:data_drive=16'hf41c;
7:data_drive=16'hf01d;
8:data_drive=mem_word;
default:data_drive=16'hf01d;
endcase end
always @(posedge clk) if(reset_n && !readM_r && address_r==8 && data_r!==16'hzzzz) mem_word<=data_r;
task check; begin samples=samples+1; if((readM_r !== readM_d) || (address_r !== address_d) || (num_inst_r !== num_inst_d) || (output_port_r !== output_port_d) || (data_r !== data_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "not_self_contain__Prob006_cpu_top",$time);end end endtask
initial reset_n=0;
integer k; initial begin
#2; check; #18;
reset_n=1;
inputReady=0;
for(k=0;k<500;k=k+1) begin @(negedge clk); #1;
inputReady=1;
if(k%137==136) reset_n=0; else reset_n=1;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
