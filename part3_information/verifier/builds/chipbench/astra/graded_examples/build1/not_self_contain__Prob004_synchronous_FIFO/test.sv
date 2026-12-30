`timescale 1ns/1ps
module Ref_Test_FIFO #(parameter WIDTH=8, DEPTH=16)(output integer errors=0, samples=0, output reg completed=0);
reg clk=0;
reg rst_n=0;
reg winc=0;
reg rinc=0;
reg [WIDTH-1:0] wdata=0;
wire wfull_ref, wfull_dut;
wire rempty_ref, rempty_dut;
wire [WIDTH-1:0] rdata_ref, rdata_dut;

integer i,j,k;
reg checking=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) oracle (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
TopModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) candidate (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((wfull_ref !== wfull_dut) || (rempty_ref !== rempty_dut) || ((^rdata_ref !== 1'bx) && (rdata_ref !== rdata_dut))) begin
       if(errors<5) $display("Mismatch at %0t", $time);
       errors=errors+1;
     end
   end
 end
endtask
task tick;
 begin
   #2; check;
   clk=1; #2; check;
   clk=0; #2; check;
 end
endtask
task reset_again;
 begin
   rst_n=0; #1; check;
   repeat(3) tick;
   rst_n=1; #1; check;
 end
endtask

initial begin
rst_n=1; #1; rst_n=0;
clk=1; #2; clk=0; #2; checking=1; check;
repeat(2) tick;
rst_n=1; #2; check;
// Empty reads, fill to full, rejected overflow, and drain to empty.
winc=0;rinc=1;repeat(4) tick;rinc=0;winc=1;
for(i=0;i<24;i=i+1) begin wdata=i^8'ha7;tick;end
winc=1;rinc=1;repeat(25) begin wdata=random_word();tick;end
winc=0;repeat(24) tick;
for(i=0;i<8;i=i+1) begin rinc=0;winc=1;repeat(18) begin wdata=random_word();tick;end winc=0;rinc=1;repeat(18) tick;end
repeat(1800) begin winc=random_word();rinc=random_word();wdata=random_word();tick;end
winc=0;rinc=0;reset_again;winc=1;repeat(16) begin wdata=random_word();tick;end
winc=0;rinc=1;repeat(20) tick;
completed=1;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
endmodule
module tb;
wire done0;wire [31:0] errors0,samples0;
Ref_Test_FIFO #(.WIDTH(8),.DEPTH(16)) test0(.completed(done0),.errors(errors0),.samples(samples0));
wire done1;wire [31:0] errors1,samples1;
Ref_Test_FIFO #(.WIDTH(5),.DEPTH(4)) test1(.completed(done1),.errors(errors1),.samples(samples1));
wire done2;wire [31:0] errors2,samples2;
Ref_Test_FIFO #(.WIDTH(13),.DEPTH(8)) test2(.completed(done2),.errors(errors2),.samples(samples2));
wire done3;wire [31:0] errors3,samples3;
Ref_Test_FIFO #(.WIDTH(8),.DEPTH(3)) test3(.completed(done3),.errors(errors3),.samples(samples3));
initial begin wait(done0 && done1 && done2 && done3);#1;$finish;end
final $display("Mismatches: %0d in %0d samples",(errors0+errors1+errors2+errors3)+((done0 && done1 && done2 && done3)?0:1),samples0+samples1+samples2+samples3);
endmodule
// Provided interface from the task; intentionally uninitialized, with registered reads.
module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(
 input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,
 input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
 reg [WIDTH-1:0] memory[0:DEPTH-1];
 always @(posedge wclk) if(wenc) memory[waddr]<=wdata;
 always @(posedge rclk) if(renc) rdata<=memory[raddr];
endmodule

