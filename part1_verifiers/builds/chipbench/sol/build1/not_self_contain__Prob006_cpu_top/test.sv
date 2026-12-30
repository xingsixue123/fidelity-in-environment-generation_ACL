`timescale 1ns/1ps
module tb;
reg clk=0; initial forever #5 clk=~clk;
reg  reset_n;
reg  inputReady;
wire  readM_ref, readM_dut;
wire [15:0] address_ref, address_dut;
wire [15:0] num_inst_ref, num_inst_dut;
wire [15:0] output_port_ref, output_port_dut;
reg [15:0] bus_value; reg bus_en;
wire [15:0] data_ref, data_dut;
assign data_ref=bus_en?bus_value:16'hzzzz;
assign data_dut=bus_en?bus_value:16'hzzzz;
RefModule ref_inst(.clk(clk),.reset_n(reset_n),.inputReady(inputReady),.data(data_ref),.readM(readM_ref),.address(address_ref),.num_inst(num_inst_ref),.output_port(output_port_ref));
TopModule dut_inst(.clk(clk),.reset_n(reset_n),.inputReady(inputReady),.data(data_dut),.readM(readM_dut),.address(address_dut),.num_inst(num_inst_dut),.output_port(output_port_dut));
integer errors=0,samples=0;
always @(posedge clk or negedge clk) begin
 #1; if($time>20 && (reset_n && $time>25)) begin samples=samples+1; if({readM_ref,address_ref,num_inst_ref,output_port_ref,data_ref} !== {readM_dut,address_dut,num_inst_dut,output_port_dut,data_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{readM_ref,address_ref,num_inst_ref,output_port_ref,data_ref},{readM_dut,address_dut,num_inst_dut,output_port_dut,data_dut}); end end
end

reg [15:0] mem20=0;
always @* begin
 bus_en=0;bus_value=0;
 if(readM_ref) begin
  bus_en=1;
  case(address_ref)
   0:bus_value=16'h4105; // ADI r1 = 5
   1:bus_value=16'h4603; // ADI r2 = r1+3
   2:bus_value=16'hf6c0; // ADD r3 = r1+r2
   3:bus_value=16'hfc1c; // WWD r3
   4:bus_value=16'h8320; // SWD r3 to 0x20
   5:bus_value=16'h7220; // LWD r2 from 0x20
   6:bus_value=16'hf81c; // WWD r2
   7:bus_value=16'h9000; // JMP 0
   16'h20:bus_value=mem20;
   default:bus_value=16'h9000;
  endcase
 end
end
always @(posedge clk) if(reset_n && !readM_ref && address_ref==16'h20) mem20<=data_ref;
integer step;
initial begin reset_n=0;inputReady=1;#17;reset_n=1;
 for(step=0;step<600;step=step+1) begin @(negedge clk);inputReady=(step%7!=0 && step%7!=1);end
 #2;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
