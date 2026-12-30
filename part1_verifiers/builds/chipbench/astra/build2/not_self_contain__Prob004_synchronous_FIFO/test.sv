`timescale 1ns/1ps
module Ref_FIFO_case #(parameter WIDTH=8, DEPTH=16)(output reg done=0);
reg clk = 0;
reg rst_n = 0;
reg winc = 0;
reg rinc = 0;
reg [WIDTH-1:0] wdata = 0;
wire wfull_ref;
wire wfull_dut;
wire rempty_ref;
wire rempty_dut;
wire [WIDTH-1:0] rdata_ref;
wire [WIDTH-1:0] rdata_dut;
RefModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) oracle(
    .clk(clk),
    .rst_n(rst_n),
    .winc(winc),
    .rinc(rinc),
    .wdata(wdata),
    .wfull(wfull_ref),
    .rempty(rempty_ref),
    .rdata(rdata_ref)
);
TopModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) dut(
    .clk(clk),
    .rst_n(rst_n),
    .winc(winc),
    .rinc(rinc),
    .wdata(wdata),
    .wfull(wfull_dut),
    .rempty(rempty_dut),
    .rdata(rdata_dut)
);

integer errors=0, samples=0;
bit checking=0, completed=0;
integer i,j,k,t;
reg [31:0] rng=32'h72a40d19;
function [31:0] rnd;
 begin rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5); rnd=rng; end
endfunction
function [31:0] edgeval(input integer x);
 begin case(x%10)
 0:edgeval=0;1:edgeval=1;2:edgeval=32'hffffffff;3:edgeval=32'h80000000;
 4:edgeval=32'h7fffffff;5:edgeval=32'haaaaaaaa;6:edgeval=32'h55555555;
 7:edgeval=31;8:edgeval=32;default:edgeval=32'hffffffe0; endcase end
endfunction
task check;
 reg bad;
 begin if(checking) begin
 bad=0; samples=samples+1;
 if(wfull_dut!==wfull_ref || rempty_dut!==rempty_ref)bad=1;
if(data_known && rdata_dut!==rdata_ref)bad=1;
 if(bad) errors=errors+1;
 end end
endtask

task tick; begin
 #2; check(); #3; clk=1; #1; check(); #4; clk=0; #1; check();
end endtask
task reset_again; begin
 // Entire reset pulse is between clock edges: catches a synchronous-only state reset.
 rst_n=0; #1; check(); rst_n=1; #1; check(); tick(); tick();
end endtask

bit data_known=0;
always @(posedge clk or negedge rst_n)if(!rst_n)data_known<=0;else if(rinc && !rempty_ref)data_known<=1;
initial begin

rst_n=1; #2; rst_n=0; #1; checking=1; check(); tick(); tick(); checking=1; check(); rst_n=1; #1; check();
winc=0;rinc=1;repeat(4)tick();rinc=0;winc=1;
for(i=0;i<DEPTH+4;i=i+1)begin wdata=i*37+5;tick();end
rinc=1;repeat(4)tick();winc=0;repeat(DEPTH+4)tick();
for(i=0;i<6;i=i+1)begin
rinc=0;winc=1;for(j=0;j<DEPTH;j=j+1)begin wdata=rnd();tick();end
winc=0;rinc=1;repeat(DEPTH)tick();end
for(i=0;i<1800;i=i+1)begin winc=rnd();rinc=rnd();wdata=rnd();tick();if(i%431==0)reset_again();end
completed=1; done=1;
end
endmodule
module tb;
wire d0,d1,d2;
Ref_FIFO_case #(.WIDTH(8),.DEPTH(16)) c0(d0);
Ref_FIFO_case #(.WIDTH(5),.DEPTH(4)) c1(d1);
Ref_FIFO_case #(.WIDTH(13),.DEPTH(32)) c2(d2);
initial begin wait(d0 && d1 && d2);#1;$finish;end
initial begin #20000000;$display("TIMEOUT");$finish;end
final begin
if(!(d0 && d1 && d2))$display("TIMEOUT: unfinished FIFO tests");
$display("Mismatches: %0d in %0d samples",c0.errors+c1.errors+c2.errors,c0.samples+c1.samples+c2.samples);end
endmodule

// The prompt promises this unreset, registered-read RAM to submitted designs.
module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(
input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,
input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
always @(posedge wclk)if(wenc)RAM_MEM[waddr]<=wdata;
always @(posedge rclk)if(renc)rdata<=RAM_MEM[raddr];
endmodule
