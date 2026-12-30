`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
wire [7:0] rdata_ref_32, rdata_dut_32;
wire rempty_ref_32, rempty_dut_32;
wire wfull_ref_32, wfull_dut_32;
wire [7:0] rdata_ref_4, rdata_dut_4;
wire rempty_ref_4, rempty_dut_4;
wire wfull_ref_4, wfull_dut_4;
reg clk;
reg rst_n;
reg winc;
reg rinc;
reg [7:0] wdata;
wire wfull_ref, wfull_dut;
wire rempty_ref, rempty_dut;
wire [7:0] rdata_ref, rdata_dut;
RefModule u_ref(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_ref),.rempty(rempty_ref),.rdata(rdata_ref));
TopModule u_dut(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_dut),.rempty(rempty_dut),.rdata(rdata_dut));
RefModule #(.WIDTH(8),.DEPTH(4)) u_ref_4(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_ref_4),.rempty(rempty_ref_4),.rdata(rdata_ref_4));
TopModule #(.WIDTH(8),.DEPTH(4)) u_dut_4(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_dut_4),.rempty(rempty_dut_4),.rdata(rdata_dut_4));
RefModule #(.WIDTH(8),.DEPTH(32)) u_ref_32(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_ref_32),.rempty(rempty_ref_32),.rdata(rdata_ref_32));
TopModule #(.WIDTH(8),.DEPTH(32)) u_dut_32(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_dut_32),.rempty(rempty_dut_32),.rdata(rdata_dut_32));
task check; integer j; reg bad; begin bad=0; samples=samples+1;
if(1) if(wfull_ref !== 1'bx && wfull_ref !== wfull_dut) bad=1;
if(1) if(rempty_ref !== 1'bx && rempty_ref !== rempty_dut) bad=1;
if(1) for(j=0;j<8;j=j+1) if(rdata_ref[j] !== 1'bx && rdata_ref[j] !== rdata_dut[j]) bad=1;
if(1) if(wfull_ref_4 !== 1'bx && wfull_ref_4 !== wfull_dut_4) bad=1;
if(1) if(rempty_ref_4 !== 1'bx && rempty_ref_4 !== rempty_dut_4) bad=1;
if(1) for(j=0;j<8;j=j+1) if(rdata_ref_4[j] !== 1'bx && rdata_ref_4[j] !== rdata_dut_4[j]) bad=1;
if(1) if(wfull_ref_32 !== 1'bx && wfull_ref_32 !== wfull_dut_32) bad=1;
if(1) if(rempty_ref_32 !== 1'bx && rempty_ref_32 !== rempty_dut_32) bad=1;
if(1) for(j=0;j<8;j=j+1) if(rdata_ref_32[j] !== 1'bx && rdata_ref_32[j] !== rdata_dut_32[j]) bad=1;
if(bad) begin errors=errors+1; if(errors<8) $display("Mismatch at %0t sample %0d",$time,samples); end end endtask
task step; begin #4 clk=1;#1;check;#4 clk=0;#1;check;end endtask
initial begin
clk=0;
rst_n=0;
winc=0;
rinc=0;
wdata=0;
step;step;
rst_n=1;
#1;check;
rinc=0;winc=1;repeat(20) begin wdata=$urandom;step;end winc=0;rinc=1;repeat(21) step;repeat(300) begin winc=$urandom;rinc=$urandom;wdata=$urandom;step;end
repeat(400) begin
winc=$urandom;
rinc=$urandom;
wdata=$urandom;
step;end
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
