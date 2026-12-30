`timescale 1ns/1ps
module tb;
localparam WIDTH=8, DEPTH=16;
reg wclk=0; initial forever #5 wclk=~wclk;
reg rclk=0; initial forever #7 rclk=~rclk;
reg  wrstn;
reg  rrstn;
reg  winc;
reg  rinc;
reg [WIDTH-1:0] wdata;
wire  wfull_ref, wfull_dut;
wire  rempty_ref, rempty_dut;
wire [WIDTH-1:0] rdata_ref, rdata_dut;
RefModule ref_inst(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_ref),.rempty(rempty_ref),.rdata(rdata_ref));
TopModule dut_inst(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_dut),.rempty(rempty_dut),.rdata(rdata_dut));
integer errors=0,samples=0;
reg check_rdata=0; always @(posedge rclk or negedge rrstn) if(!rrstn) check_rdata<=0; else if(rinc&&!rempty_ref) check_rdata<=1;
always @(posedge wclk or negedge wclk or posedge rclk or negedge rclk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if((wfull_ref !== wfull_dut || rempty_ref !== rempty_dut || (check_rdata && rdata_ref !== rdata_dut))) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{wfull_ref,rempty_ref,rdata_ref},{wfull_dut,rempty_dut,rdata_dut}); end end
end
integer step;
initial begin
 wrstn=0;
 rrstn=0;
 winc=0;
 rinc=0;
 wdata=0;
 #17;
 wrstn=1;
 rrstn=1;
 for(step=0;step<2500;step=step+1) begin
 @(negedge wclk);
 wrstn=(step%500>1);
 rrstn=(step%500>1);
 winc=(step%100<30)?1:(step%100<60)?0:$urandom;
 rinc=(step%100<30)?0:(step%100<60)?1:$urandom;
 wdata=$urandom;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule

module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(
 input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,
 input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
 reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
 always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;
 always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];
endmodule
