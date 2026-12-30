`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg wclk=0;
reg rclk=0;
reg wrstn=0;
reg rrstn=0;
reg winc=0;
reg rinc=0;
reg [7:0] wdata=0;
wire wfull_ref, wfull_dut;
wire rempty_ref, rempty_dut;
wire [7:0] rdata_ref, rdata_dut;
initial forever #5 wclk=~wclk;
initial begin #2; forever #7 rclk=~rclk; end
RefModule good(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
TopModule dut(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));
task check; begin
samples=samples+1;
if (wfull_ref !== 1'bx && wfull_dut !== wfull_ref) errors=errors+1;
if (rempty_ref !== 1'bx && rempty_dut !== rempty_ref) errors=errors+1;
for(integer bitidx=0; bitidx<8; bitidx=bitidx+1) if (rdata_ref[bitidx] !== 1'bx && rdata_dut[bitidx] !== rdata_ref[bitidx]) errors=errors+1;
end endtask
always @(posedge wclk) begin #1; check(); end
always @(negedge wclk) begin #1; check(); end
always @(posedge rclk) begin #1; check(); end
always @(negedge rclk) begin #1; check(); end
initial begin
wrstn=0;
rrstn=0;
repeat(3) @(negedge wclk);
wrstn=1;
rrstn=1;
for(step=0;step<360;step=step+1) begin
@(negedge wclk);
winc=(step<70 || step>=190 && step<260 || step%7<3); rinc=(step>=80 && step<185 || step>=260 || step%11==0); wdata=step ^ (step>>4);
if (step==180) begin wrstn=0; rrstn=0; end else if(step==182) begin wrstn=1; rrstn=1; end
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(
 input wclk, wenc, input [$clog2(DEPTH)-1:0] waddr, input [WIDTH-1:0] wdata,
 input rclk, renc, input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata);
 reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
 always @(posedge wclk) if (wenc) RAM_MEM[waddr] <= wdata;
 always @(posedge rclk) if (renc) rdata <= RAM_MEM[raddr];
endmodule
