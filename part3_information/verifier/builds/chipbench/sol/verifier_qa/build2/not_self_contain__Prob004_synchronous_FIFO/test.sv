`timescale 1ns/1ps
module tb;
integer errors=0,samples=0,i,j;
reg clk;
reg rst_n;
reg winc;
reg rinc;
reg [7:0] wdata;
wire wfull_ref, wfull_dut;
wire rempty_ref, rempty_dut;
wire [7:0] rdata_ref, rdata_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_ref),.rempty(rempty_ref),.rdata(rdata_ref));
TopModule dut(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull_dut),.rempty(rempty_dut),.rdata(rdata_dut));
wire full4_ref,full4_dut,empty4_ref,empty4_dut,full32_ref,full32_dut,empty32_ref,empty32_dut;
wire [7:0] data4_ref,data4_dut,data32_ref,data32_dut;
RefModule #(.WIDTH(8),.DEPTH(4)) good4(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(full4_ref),.rempty(empty4_ref),.rdata(data4_ref));
TopModule #(.WIDTH(8),.DEPTH(4)) dut4(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(full4_dut),.rempty(empty4_dut),.rdata(data4_dut));
RefModule #(.WIDTH(8),.DEPTH(32)) good32(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(full32_ref),.rempty(empty32_ref),.rdata(data32_ref));
TopModule #(.WIDTH(8),.DEPTH(32)) dut32(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(full32_dut),.rempty(empty32_dut),.rdata(data32_dut));
task check; begin samples=samples+1;
if (wfull_ref!==1'bx && wfull_ref !== wfull_dut) errors=errors+1;
if (rempty_ref!==1'bx && rempty_ref !== rempty_dut) errors=errors+1;
for(j=0;j<8;j=j+1) if(rdata_ref[j]!==1'bx && rdata_ref[j]!==rdata_dut[j]) errors=errors+1;
if(full4_ref!==1'bx && full4_ref!==full4_dut) errors=errors+1;
if(empty4_ref!==1'bx && empty4_ref!==empty4_dut) errors=errors+1;
if(full32_ref!==1'bx && full32_ref!==full32_dut) errors=errors+1;
if(empty32_ref!==1'bx && empty32_ref!==empty32_dut) errors=errors+1;
for(j=0;j<8;j=j+1) begin
if(data4_ref[j]!==1'bx && data4_ref[j]!==data4_dut[j]) errors=errors+1;
if(data32_ref[j]!==1'bx && data32_ref[j]!==data32_dut[j]) errors=errors+1;
end
end endtask
initial begin
rst_n=0;
winc=0;
rinc=0;
wdata=0;
#1; check; repeat(3) @(negedge clk);
rst_n=1;
for(i=0;i<1000;i=i+1) begin
@(negedge clk);
winc=(i<45 || (i>=90 && i<180 && i%3!=0)) ? 1 : (i<90 ? 0 : ($urandom%2));
rinc=(i<45 ? 0 : i<90 ? 1 : ($urandom%2));
wdata=$urandom;
#1; check; @(posedge clk); #1; check;
if(i==500) begin
rst_n=0;
#1;check;
rst_n=1;
end
end #2;$finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
